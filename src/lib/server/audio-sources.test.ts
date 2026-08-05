import { describe, expect, it } from 'vitest';

import { AUDIO_MANIFEST } from './audio-manifest';
import { AUDIO_SOURCES, getAudioSource } from './audio-sources';

describe('manifest-backed audio sources', () => {
	it('derives every pinned upstream source from the checked-in manifest', () => {
		expect(Object.keys(AUDIO_SOURCES)).toEqual(AUDIO_MANIFEST.clips.map((clip) => clip.id));
		expect(getAudioSource('quiz-clip-020')).toEqual({
			id: 'quiz-clip-020',
			upstreamUrl:
				'https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/1cca811bb8ea4d370345f108f00518167040282c/fi_fi/fi_fi_0345.wav',
			byteLength: 359_084,
			sha256: 'd09cc4a3fafa75d2239687a6166c13252dad10145d26837d961bc737c8eb07e9',
			normalization: {
				method: 'ffmpeg-linear-gain-v1',
				gainDb: 10,
				outputSampleRateHz: 16_000,
				outputChannels: 1,
				byteLength: 359_118,
				sha256: 'dcee7dab2e2d61e339b5b9aeca51087ce3efcef0e16677cf1c61abbc16acacf5'
			}
		});
	});

	it('returns no source for an unknown public clip ID', () => {
		expect(getAudioSource('quiz-clip-999')).toBeUndefined();
	});
});
