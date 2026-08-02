import { describe, expect, it } from 'vitest';

import { AUDIO_LOAD_ERROR, AUDIO_TIMEOUT_ERROR, getPlayerView } from './player';

describe('audio player view', () => {
	it('offers replay after playback ends', () => {
		expect(getPlayerView('ended')).toEqual({
			buttonLabel: 'Replay clip',
			disabled: false,
			statusMessage: 'Playback finished. Replay when ready.'
		});
	});

	it('shows a useful, retryable remote-loading error', () => {
		expect(getPlayerView('error')).toEqual({
			buttonLabel: 'Try again',
			disabled: false,
			statusMessage: AUDIO_LOAD_ERROR
		});
	});

	it('distinguishes a remote timeout from other failures', () => {
		expect(getPlayerView('timeout')).toEqual({
			buttonLabel: 'Try again',
			disabled: false,
			statusMessage: AUDIO_TIMEOUT_ERROR
		});
	});
});
