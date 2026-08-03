import { describe, expect, it } from 'vitest';

import { AUDIO_MANIFEST } from './audio-manifest';
import { AUDIO_SOURCES, getAudioSource } from './audio-sources';

describe('manifest-backed audio sources', () => {
	it('derives every pinned upstream source from the checked-in manifest', () => {
		expect(Object.keys(AUDIO_SOURCES)).toEqual(AUDIO_MANIFEST.clips.map((clip) => clip.id));
		expect(getAudioSource('quiz-clip-005')).toEqual({
			id: 'quiz-clip-005',
			upstreamUrl:
				'https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/1cca811bb8ea4d370345f108f00518167040282c/da_dk/da_dk_0000.wav',
			byteLength: 163_244,
			sha256: '05e5e021501884b9e98fd0b74b0f040e3c1283b1079fb77c0c6745e12e1bfed6'
		});
	});

	it('returns no source for an unknown public clip ID', () => {
		expect(getAudioSource('quiz-clip-999')).toBeUndefined();
	});
});
