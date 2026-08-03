import { AUDIO_MANIFEST } from './audio-manifest';

export type AudioSource = {
	id: string;
	upstreamUrl: string;
	byteLength: number;
	sha256: string;
};

const baseUrl = 'https://huggingface.co/datasets/FluidInference/fleurs-full/resolve';

export const AUDIO_SOURCES: Record<string, AudioSource> = Object.fromEntries(
	AUDIO_MANIFEST.clips.map((clip) => [
		clip.id,
		{
			id: clip.id,
			upstreamUrl: `${baseUrl}/${clip.sourceRelease}/${clip.sourcePath}`,
			byteLength: clip.byteLength,
			sha256: clip.sha256
		}
	])
);

export function getAudioSource(clipId: string): AudioSource | undefined {
	return AUDIO_SOURCES[clipId];
}
