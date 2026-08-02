export const FLEURS_MIRROR_REVISION = '1cca811bb8ea4d370345f108f00518167040282c';

export const AUDIO_CLIPS = [
	{
		id: 'fleurs-sv-se-0000',
		label: 'Clip 1',
		durationMs: 5760
	},
	{
		id: 'fleurs-sv-se-0001',
		label: 'Clip 2',
		durationMs: 12_780
	},
	{
		id: 'fleurs-sv-se-0002',
		label: 'Clip 3',
		durationMs: 8280
	}
] as const;

export type AudioClip = (typeof AUDIO_CLIPS)[number];
export type AudioClipId = AudioClip['id'];

export function getAudioEndpoint(clipId: AudioClipId): string {
	return `/api/audio/${clipId}`;
}
