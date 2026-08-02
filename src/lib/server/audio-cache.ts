import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import type { AudioSource } from './audio-sources';

export type AudioCacheStatus = 'hit' | 'miss' | 'shared';

export type CachedAudio = {
	bytes: Uint8Array;
	status: AudioCacheStatus;
};

type AudioCacheOptions = {
	cacheDirectory?: string;
	fetcher?: typeof fetch;
};

function checksum(bytes: Uint8Array): string {
	return createHash('sha256').update(bytes).digest('hex');
}

function hasExpectedIntegrity(bytes: Uint8Array, source: AudioSource): boolean {
	return bytes.byteLength === source.byteLength && checksum(bytes) === source.sha256;
}

export function createAudioCache(options: AudioCacheOptions = {}) {
	const cacheDirectory = options.cacheDirectory ?? resolve('.cache', 'audio');
	const fetcher = options.fetcher ?? fetch;
	const inFlight = new Map<string, Promise<Uint8Array>>();

	function cachePath(source: AudioSource): string {
		return resolve(cacheDirectory, `${source.id}.wav`);
	}

	async function readValidCacheEntry(source: AudioSource): Promise<Uint8Array | null> {
		try {
			const bytes = await readFile(cachePath(source));
			return hasExpectedIntegrity(bytes, source) ? bytes : null;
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
		const targetPath = cachePath(source);
		const temporaryPath = `${targetPath}.${randomUUID()}.tmp`;

		try {
			await writeFile(temporaryPath, bytes);
			await rename(temporaryPath, targetPath);
		} finally {
			await unlink(temporaryPath).catch(() => undefined);
		}

		return bytes;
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
