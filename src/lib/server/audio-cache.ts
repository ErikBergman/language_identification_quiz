import { createHash, randomUUID } from 'node:crypto';
import { execFile } from 'node:child_process';
import { mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { promisify } from 'node:util';

import type { AudioSource } from './audio-sources';

export type AudioCacheStatus = 'hit' | 'miss' | 'shared';

export type CachedAudio = {
	bytes: Uint8Array;
	status: AudioCacheStatus;
};

type AudioCacheOptions = {
	cacheDirectory?: string;
	fetcher?: typeof fetch;
	processor?: (bytes: Uint8Array, source: AudioSource) => Promise<Uint8Array>;
};

const execFileAsync = promisify(execFile);

function checksum(bytes: Uint8Array): string {
	return createHash('sha256').update(bytes).digest('hex');
}

function hasExpectedIntegrity(
	bytes: Uint8Array,
	expected: { byteLength: number; sha256: string }
): boolean {
	return bytes.byteLength === expected.byteLength && checksum(bytes) === expected.sha256;
}

async function normalizeAudio(
	bytes: Uint8Array,
	source: AudioSource,
	cacheDirectory: string
): Promise<Uint8Array> {
	if (!source.normalization) return bytes;
	const token = randomUUID();
	const inputPath = resolve(cacheDirectory, `${source.id}.${token}.source.wav`);
	const outputPath = resolve(cacheDirectory, `${source.id}.${token}.normalized.wav`);
	await writeFile(inputPath, bytes);
	try {
		await execFileAsync('ffmpeg', [
			'-hide_banner',
			'-loglevel',
			'error',
			'-y',
			'-i',
			inputPath,
			'-af',
			`volume=${source.normalization.gainDb.toFixed(2)}dB`,
			'-ar',
			String(source.normalization.outputSampleRateHz),
			'-ac',
			String(source.normalization.outputChannels),
			'-c:a',
			'pcm_s16le',
			outputPath
		]);
		return new Uint8Array(await readFile(outputPath));
	} finally {
		await Promise.all([
			unlink(inputPath).catch(() => undefined),
			unlink(outputPath).catch(() => undefined)
		]);
	}
}

export function createAudioCache(options: AudioCacheOptions = {}) {
	const cacheDirectory = options.cacheDirectory ?? resolve('.cache', 'audio');
	const fetcher = options.fetcher ?? fetch;
	const processor =
		options.processor ??
		((bytes: Uint8Array, source: AudioSource) => normalizeAudio(bytes, source, cacheDirectory));
	const inFlight = new Map<string, Promise<Uint8Array>>();

	function cachePath(source: AudioSource): string {
		return resolve(cacheDirectory, `${source.id}.wav`);
	}

	async function readValidCacheEntry(source: AudioSource): Promise<Uint8Array | null> {
		try {
			const bytes = await readFile(cachePath(source));
			return hasExpectedIntegrity(bytes, source.normalization ?? source) ? bytes : null;
		} catch (error) {
			if (error instanceof Error && 'code' in error && error.code === 'ENOENT') return null;
			throw error;
		}
	}

	async function downloadAndStore(source: AudioSource): Promise<Uint8Array> {
		const response = await fetcher(source.upstreamUrl, {
			headers: { accept: 'audio/wav' },
			redirect: 'follow'
		});

		if (!response.ok) {
			throw new Error(`Audio upstream returned status ${response.status} for ${source.id}.`);
		}

		const bytes = new Uint8Array(await response.arrayBuffer());
		if (!hasExpectedIntegrity(bytes, source)) {
			throw new Error(`Audio upstream failed integrity validation for ${source.id}.`);
		}

		await mkdir(cacheDirectory, { recursive: true });
		const deliveredBytes = await processor(bytes, source);
		if (!hasExpectedIntegrity(deliveredBytes, source.normalization ?? source)) {
			throw new Error(`Normalized audio failed integrity validation for ${source.id}.`);
		}
		const targetPath = cachePath(source);
		const temporaryPath = `${targetPath}.${randomUUID()}.tmp`;

		try {
			await writeFile(temporaryPath, deliveredBytes);
			await rename(temporaryPath, targetPath);
		} finally {
			await unlink(temporaryPath).catch(() => undefined);
		}

		return deliveredBytes;
	}

	async function get(source: AudioSource): Promise<CachedAudio> {
		const cachedBytes = await readValidCacheEntry(source);
		if (cachedBytes) return { bytes: cachedBytes, status: 'hit' };

		const sharedDownload = inFlight.get(source.id);
		if (sharedDownload) {
			return { bytes: await sharedDownload, status: 'shared' };
		}

		const download = downloadAndStore(source);
		inFlight.set(source.id, download);

		try {
			return { bytes: await download, status: 'miss' };
		} finally {
			inFlight.delete(source.id);
		}
	}

	return { get };
}

export const audioCache = createAudioCache();
