export type PlaybackPhase = 'ready' | 'loading' | 'playing' | 'ended' | 'timeout' | 'error';

export type PlayerView = {
	buttonLabel: string;
	disabled: boolean;
	statusMessage: string;
};

export const AUDIO_LOAD_ERROR =
	'This remote audio clip could not be fetched or played. Check your connection and try again.';

export const AUDIO_TIMEOUT_ERROR = 'The remote audio clip took too long to load. Try again.';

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
		case 'timeout':
			return {
				buttonLabel: 'Try again',
				disabled: false,
				statusMessage: AUDIO_TIMEOUT_ERROR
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
