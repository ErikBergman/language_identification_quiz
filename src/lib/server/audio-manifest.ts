import type { PublicAudioManifest } from '$lib/audio-clips';
import { validateAudioManifest } from '$lib/audio-manifest';
import { validateManifestLanguagesAgainstInventory } from '$lib/language-inventory';

import rawManifest from './data/audio-manifest.json';
import { LANGUAGE_INVENTORY } from './language-inventory';

export const AUDIO_MANIFEST = validateAudioManifest(rawManifest);
validateManifestLanguagesAgainstInventory(AUDIO_MANIFEST.languages, LANGUAGE_INVENTORY);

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
