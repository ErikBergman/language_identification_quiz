import { createHash } from 'node:crypto';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { afterEach, describe, expect, it, vi } from 'vitest';

import { createAudioCache } from './audio-cache';
import type { AudioSource } from './audio-sources';

const audioBytes = new TextEncoder().encode('known audio bytes');
const source: AudioSource = {
	id: 'quiz-clip-001',
	upstreamUrl: 'https://example.test/audio.wav',
	byteLength: audioBytes.byteLength,
	sha256: createHash('sha256').update(audioBytes).digest('hex')
};

let cacheDirectory: string | undefined;

afterEach(async () => {
	if (cacheDirectory) await rm(cacheDirectory, { recursive: true, force: true });
	cacheDirectory = undefined;
});

async function makeCache(
	fetcher: typeof fetch,
	processor?: (bytes: Uint8Array, source: AudioSource) => Promise<Uint8Array>
) {
	cacheDirectory = await mkdtemp(join(tmpdir(), 'language-quiz-audio-cache-'));
	return createAudioCache({ cacheDirectory, fetcher, processor });
}

function audioResponse(bytes = audioBytes): Response {
	return new Response(new Uint8Array(bytes), {
		status: 200,
		headers: { 'content-type': 'audio/wav' }
	});
}

describe('local audio cache', () => {
	it('downloads once and serves the verified disk entry afterward', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(audioResponse());
		const cache = await makeCache(fetcher);

		const first = await cache.get(source);
		const second = await cache.get(source);

		expect(first.status).toBe('miss');
		expect(second.status).toBe('hit');
		expect(first.bytes).toEqual(audioBytes);
		expect(fetcher).toHaveBeenCalledTimes(1);
	});

	it('shares one in-flight download between concurrent requests', async () => {
		const fetcher = vi.fn<typeof fetch>().mockImplementation(async () => audioResponse());
		const cache = await makeCache(fetcher);

		const [first, second] = await Promise.all([cache.get(source), cache.get(source)]);

		expect([first.status, second.status].sort()).toEqual(['miss', 'shared']);
		expect(fetcher).toHaveBeenCalledTimes(1);
	});

	it('rejects bytes that do not match the pinned manifest', async () => {
		const fetcher = vi
			.fn<typeof fetch>()
			.mockResolvedValue(audioResponse(new TextEncoder().encode('unexpected')));
		const cache = await makeCache(fetcher);

		await expect(cache.get(source)).rejects.toThrow('integrity validation');
	});

	it('verifies and caches normalized bytes after verifying the remote original', async () => {
		const normalizedBytes = new TextEncoder().encode('normalized audio bytes');
		const normalizedSource: AudioSource = {
			...source,
			normalization: {
				method: 'ffmpeg-linear-gain-v1',
				gainDb: 4.25,
				outputSampleRateHz: 16_000,
				outputChannels: 1,
				byteLength: normalizedBytes.byteLength,
				sha256: createHash('sha256').update(normalizedBytes).digest('hex')
			}
		};
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(audioResponse());
		const processor = vi.fn().mockResolvedValue(normalizedBytes);
		const cache = await makeCache(fetcher, processor);

		const first = await cache.get(normalizedSource);
		const second = await cache.get(normalizedSource);

		expect(first.bytes).toEqual(normalizedBytes);
		expect(second.status).toBe('hit');
		expect(processor).toHaveBeenCalledOnce();
		expect(fetcher).toHaveBeenCalledOnce();
	});

	it('rejects a normalized output that does not match its derived checksum', async () => {
		const normalizedSource: AudioSource = {
			...source,
			normalization: {
				method: 'ffmpeg-linear-gain-v1',
				gainDb: 4.25,
				outputSampleRateHz: 16_000,
				outputChannels: 1,
				byteLength: 12,
				sha256: 'a'.repeat(64)
			}
		};
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(audioResponse());
		const processor = vi.fn().mockResolvedValue(new TextEncoder().encode('wrong'));
		const cache = await makeCache(fetcher, processor);

		await expect(cache.get(normalizedSource)).rejects.toThrow(
			'Normalized audio failed integrity validation'
		);
	});
});
