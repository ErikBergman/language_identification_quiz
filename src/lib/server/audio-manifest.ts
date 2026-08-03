import type { PublicAudioManifest } from '$lib/audio-clips';
import { validateAudioManifest } from '$lib/audio-manifest';

import rawManifest from './data/audio-manifest.json';

export const AUDIO_MANIFEST = validateAudioManifest(rawManifest);

export const PUBLIC_AUDIO_MANIFEST: PublicAudioManifest = {
	sourceRelease: AUDIO_MANIFEST.clips[0].sourceRelease,
	languages: AUDIO_MANIFEST.languages.map((language) => ({
		id: language.id,
		name: language.name
	})),
	clips: AUDIO_MANIFEST.clips.map((clip, index) => ({
		id: clip.id,
		languageId: clip.languageId,
		label: `Clip ${index + 1}`,
		durationMs: clip.durationMs
	}))
};
