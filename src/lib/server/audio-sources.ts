import { FLEURS_MIRROR_REVISION, type AudioClipId } from '$lib/audio-clips';

export type AudioSource = {
	id: AudioClipId;
	upstreamUrl: string;
	byteLength: number;
	sha256: string;
};

const baseUrl =
	`https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/${FLEURS_MIRROR_REVISION}/sv_se`;

export const AUDIO_SOURCES: Record<AudioClipId, AudioSource> = {
	'fleurs-sv-se-0000': {
		id: 'fleurs-sv-se-0000',
		upstreamUrl: `${baseUrl}/sv_se_0000.wav`,
		byteLength: 184_364,
		sha256: '4ce51fa5d46e06a5f5ceecf5305342c523abae26b99f829f8aab3643a0d90c10'
	},
	'fleurs-sv-se-0001': {
		id: 'fleurs-sv-se-0001',
		upstreamUrl: `${baseUrl}/sv_se_0001.wav`,
		byteLength: 409_004,
		sha256: 'dab4b0df4f875b9ea865b630acd0872d009a7c0031c7a15bdeabe521dd283494'
	},
	'fleurs-sv-se-0002': {
		id: 'fleurs-sv-se-0002',
		upstreamUrl: `${baseUrl}/sv_se_0002.wav`,
		byteLength: 265_004,
		sha256: '5f34554080ae51d81fd1a634591a76579b60d2f770ca5f3bc9656d84aa21ef95'
	}
};

export function getAudioSource(clipId: string): AudioSource | undefined {
	return AUDIO_SOURCES[clipId as AudioClipId];
}
