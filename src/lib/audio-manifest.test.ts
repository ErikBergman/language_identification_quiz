import { describe, expect, it } from 'vitest';

import { validateAudioManifest } from './audio-manifest';
import { AUDIO_MANIFEST } from './server/audio-manifest';

describe('audio manifest contract', () => {
	it('loads two languages with at least two attributable clips each', () => {
		expect(AUDIO_MANIFEST.languages.map((language) => language.id)).toEqual(['swe', 'dan']);

		const clipsPerLanguage = Object.fromEntries(
			AUDIO_MANIFEST.languages.map((language) => [
				language.id,
				AUDIO_MANIFEST.clips.filter((clip) => clip.languageId === language.id).length
			])
		);

		expect(clipsPerLanguage).toEqual({ swe: 3, dan: 2 });
		expect(
			AUDIO_MANIFEST.clips.every((clip) => clip.license.length > 0 && clip.attribution.length > 0)
		).toBe(true);
	});

	it('keeps every issued public clip ID bound to its original source record', () => {
		expect(
			Object.fromEntries(
				AUDIO_MANIFEST.clips.map((clip) => [clip.id, `${clip.source}:${clip.sourceRecordId}`])
			)
		).toEqual({
			'quiz-clip-001': 'fleurs:sv_se_0000',
			'quiz-clip-002': 'fleurs:sv_se_0001',
			'quiz-clip-003': 'fleurs:sv_se_0002',
			'quiz-clip-004': 'fleurs:da_dk_0001',
			'quiz-clip-005': 'fleurs:da_dk_0000'
		});
	});

	it('rejects duplicate clip IDs', () => {
		const manifest = structuredClone(AUDIO_MANIFEST);
		manifest.clips[1].id = manifest.clips[0].id;

		expect(() => validateAudioManifest(manifest)).toThrow(/duplicates quiz-clip-001/);
	});

	it('rejects clips that reference an unknown language', () => {
		const manifest = structuredClone(AUDIO_MANIFEST);
		manifest.clips[0].languageId = 'zzz';

		expect(() => validateAudioManifest(manifest)).toThrow(/reference a known language/);
	});

	it('requires license and attribution fields', () => {
		const manifest = structuredClone(AUDIO_MANIFEST);
		manifest.clips[0].license = '';
		manifest.clips[0].attribution = '';

		expect(() => validateAudioManifest(manifest)).toThrow(/clips\[0\]\.license is required/);
		expect(() => validateAudioManifest(manifest)).toThrow(/clips\[0\]\.attribution is required/);
	});
});
