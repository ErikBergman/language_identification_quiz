import { describe, expect, it } from 'vitest';

import { AUDIO_CLIPS, getAudioEndpoint } from './audio-clips';

describe('audio clip manifest', () => {
	it('contains three unique clips with local delivery endpoints', () => {
		const ids = AUDIO_CLIPS.map((clip) => clip.id);

		expect(new Set(ids).size).toBe(3);
		expect(ids.map(getAudioEndpoint)).toEqual([
			'/api/audio/fleurs-sv-se-0000',
			'/api/audio/fleurs-sv-se-0001',
			'/api/audio/fleurs-sv-se-0002'
		]);
	});
});
