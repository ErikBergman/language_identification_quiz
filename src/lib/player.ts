export type PlaybackPhase = 'ready' | 'loading' | 'playing' | 'ended' | 'error';

export type PlayerView = {
	buttonLabel: string;
	disabled: boolean;
	statusMessage: string;
};

export const AUDIO_LOAD_ERROR =
	'This audio clip could not be loaded. Check that the local fixture exists and try again.';

export function getPlayerView(phase: PlaybackPhase): PlayerView {
	switch (phase) {
		case 'loading':
			return {
				buttonLabel: 'Loading…',
				disabled: true,
				statusMessage: 'Loading audio…'
			};
		case 'playing':
			return {
				buttonLabel: 'Playing…',
				disabled: true,
				statusMessage: 'The clip is playing.'
			};
		case 'ended':
			return {
				buttonLabel: 'Replay clip',
				disabled: false,
				statusMessage: 'Playback finished. Replay when ready.'
			};
		case 'error':
			return {
				buttonLabel: 'Try again',
				disabled: false,
				statusMessage: AUDIO_LOAD_ERROR
			};
		case 'ready':
		default:
			return {
				buttonLabel: 'Play clip',
				disabled: false,
				statusMessage: 'Audio is ready.'
			};
	}
}
