import { PUBLIC_AUDIO_MANIFEST } from '$lib/server/audio-manifest';
import { getLocalDataStore } from '$lib/server/local-data';

export function load() {
	const store = getLocalDataStore();
	return {
		audioManifest: PUBLIC_AUDIO_MANIFEST,
		attemptEvents: store.listAttempts(),
		audioReports: store.listAudioReports()
	};
}
