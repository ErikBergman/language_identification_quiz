export type AudioClip = {
	id: string;
	languageId: string;
	label: string;
	durationMs: number;
};

export type PublicAudioManifest = {
	sourceRelease: string;
	languages: Array<{ id: string; name: string }>;
	clips: AudioClip[];
};

export type AudioClipId = string;

export function getAudioEndpoint(clipId: AudioClipId): string {
	return `/api/audio/${clipId}`;
}
