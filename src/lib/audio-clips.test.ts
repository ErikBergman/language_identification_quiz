import { describe, expect, it } from 'vitest';

import { getAudioEndpoint } from './audio-clips';
import { PUBLIC_AUDIO_MANIFEST } from './server/audio-manifest';

describe('audio clip manifest', () => {
	it('derives unique language-neutral delivery endpoints from the checked-in manifest', () => {
		const ids = PUBLIC_AUDIO_MANIFEST.clips.map((clip) => clip.id);

		expect(new Set(ids).size).toBe(5);
		expect(ids.map(getAudioEndpoint)).toEqual([
			'/api/audio/quiz-clip-001',
			'/api/audio/quiz-clip-002',
			'/api/audio/quiz-clip-003',
			'/api/audio/quiz-clip-004',
			'/api/audio/quiz-clip-005'
		]);
		expect(ids.every((id) => !id.includes('sv') && !id.includes('se'))).toBe(true);
	});
});
