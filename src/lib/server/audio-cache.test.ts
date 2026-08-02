import { createHash } from 'node:crypto';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { afterEach, describe, expect, it, vi } from 'vitest';

import { createAudioCache } from './audio-cache';
import type { AudioSource } from './audio-sources';

const audioBytes = new TextEncoder().encode('known audio bytes');
const source: AudioSource = {
	id: 'fleurs-sv-se-0000',
	upstreamUrl: 'https://example.test/audio.wav',
	byteLength: audioBytes.byteLength,
	sha256: createHash('sha256').update(audioBytes).digest('hex')
};

let cacheDirectory: string | undefined;

afterEach(async () => {
	if (cacheDirectory) await rm(cacheDirectory, { recursive: true, force: true });
	cacheDirectory = undefined;
});

async function makeCache(fetcher: typeof fetch) {
	cacheDirectory = await mkdtemp(join(tmpdir(), 'language-quiz-audio-cache-'));
	return createAudioCache({ cacheDirectory, fetcher });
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
});
