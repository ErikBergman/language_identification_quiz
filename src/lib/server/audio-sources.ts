import { AUDIO_MANIFEST } from './audio-manifest';

export type AudioSource = {
	id: string;
	upstreamUrl: string;
	byteLength: number;
	sha256: string;
	normalization?: {
		method: 'ffmpeg-linear-gain-v1';
		gainDb: number;
		outputSampleRateHz: number;
		outputChannels: number;
		byteLength: number;
		sha256: string;
	};
};

const baseUrl = 'https://huggingface.co/datasets/FluidInference/fleurs-full/resolve';

export const AUDIO_SOURCES: Record<string, AudioSource> = Object.fromEntries(
	AUDIO_MANIFEST.clips.map((clip) => [
		clip.id,
		{
			id: clip.id,
			upstreamUrl: `${baseUrl}/${clip.sourceRelease}/${clip.sourcePath}`,
			byteLength: clip.byteLength,
			sha256: clip.sha256,
			normalization: {
				method: clip.normalization.method,
				gainDb: clip.normalization.gainDb,
				outputSampleRateHz: clip.normalization.outputSampleRateHz,
				outputChannels: clip.normalization.outputChannels,
				byteLength: clip.normalization.byteLength,
				sha256: clip.normalization.sha256
			}
		}
	])
);

export function getAudioSource(clipId: string): AudioSource | undefined {
	return AUDIO_SOURCES[clipId];
}
