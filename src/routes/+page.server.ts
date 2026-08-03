import { PUBLIC_AUDIO_MANIFEST } from '$lib/server/audio-manifest';

export function load() {
	return { audioManifest: PUBLIC_AUDIO_MANIFEST };
}
