import { describe, expect, it } from 'vitest';

import { getAudioEndpoint } from './audio-clips';
import { PUBLIC_AUDIO_MANIFEST } from './server/audio-manifest';

describe('audio clip manifest', () => {
	it('derives unique language-neutral delivery endpoints from the checked-in manifest', () => {
		const ids = PUBLIC_AUDIO_MANIFEST.clips.map((clip) => clip.id);

		expect(new Set(ids).size).toBe(15);
		expect(ids.map(getAudioEndpoint)).toEqual(
			Array.from({ length: 15 }, (_, index) => `/api/audio/quiz-clip-${String(index + 6).padStart(3, '0')}`)
		);
		expect(ids.every((id) => !id.includes('sv') && !id.includes('se'))).toBe(true);
	});
});
