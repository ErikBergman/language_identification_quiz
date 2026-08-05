import { describe, expect, it } from 'vitest';

import { validateAudioManifest } from './audio-manifest';
import { AUDIO_MANIFEST } from './server/audio-manifest';
import retiredAudio from '../../data/retired-audio-clips.json';

describe('audio manifest contract', () => {
	it('loads five languages with three qualified speakers each', () => {
		expect(AUDIO_MANIFEST.languages.map((language) => language.id)).toEqual([
			'swe',
			'dan',
			'deu',
			'eng',
			'fin'
		]);

		const clipsPerLanguage = Object.fromEntries(
			AUDIO_MANIFEST.languages.map((language) => [
				language.id,
				AUDIO_MANIFEST.clips.filter((clip) => clip.languageId === language.id).length
			])
		);

		expect(clipsPerLanguage).toEqual({ swe: 3, dan: 3, deu: 3, eng: 3, fin: 3 });
		expect(
			AUDIO_MANIFEST.clips.every(
				(clip) =>
					clip.license.length > 0 &&
					clip.attribution.length > 0 &&
					clip.qualification.decodePassed &&
					clip.qualification.durationPassed &&
					clip.qualification.silencePassed &&
					clip.qualification.clippingPassed
			)
		).toBe(true);
		for (const language of AUDIO_MANIFEST.languages) {
			expect(
				new Set(
					AUDIO_MANIFEST.clips
						.filter((clip) => clip.languageId === language.id)
						.map((clip) => clip.speakerKey)
				).size
			).toBe(3);
		}
	});

	it('keeps every retired public clip ID bound to its original source record', () => {
		expect(
			Object.fromEntries(
				retiredAudio.clips.map((clip) => [clip.id, `${clip.source}:${clip.sourceRecordId}`])
			)
		).toEqual({
			'quiz-clip-001': 'fleurs:sv_se_0000',
			'quiz-clip-002': 'fleurs:sv_se_0001',
			'quiz-clip-003': 'fleurs:sv_se_0002',
			'quiz-clip-004': 'fleurs:da_dk_0001',
			'quiz-clip-005': 'fleurs:da_dk_0000'
		});
	});

	it('locks every current public clip ID to its automatically selected source record', () => {
		expect(
			Object.fromEntries(AUDIO_MANIFEST.clips.map((clip) => [clip.id, clip.sourceRecordId]))
		).toEqual({
			'quiz-clip-006': '17136170552072948217',
			'quiz-clip-007': '5113709023058392545',
			'quiz-clip-008': '17107064293819566066',
			'quiz-clip-009': '6873447881355850328',
			'quiz-clip-010': '4703268344004131109',
			'quiz-clip-011': '12340028161567901523',
			'quiz-clip-012': '13832031985763220779',
			'quiz-clip-013': '2746386222531531987',
			'quiz-clip-014': '1042003289011443756',
			'quiz-clip-015': '15337245025809118712',
			'quiz-clip-016': '8498124802668368222',
			'quiz-clip-017': '782459723842126581',
			'quiz-clip-018': '16369620900070164751',
			'quiz-clip-019': '16702780028313283623',
			'quiz-clip-020': '15894006638746780539'
		});
	});

	it('rejects duplicate clip IDs', () => {
		const manifest = structuredClone(AUDIO_MANIFEST);
		manifest.clips[1].id = manifest.clips[0].id;

		expect(() => validateAudioManifest(manifest)).toThrow(/duplicates quiz-clip-006/);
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

	it('requires passing qualification and a verified normalization recipe', () => {
		const manifest = structuredClone(AUDIO_MANIFEST);
		manifest.clips[0].qualification.decodePassed = false;
		manifest.clips[0].normalization.sha256 = '';

		expect(() => validateAudioManifest(manifest)).toThrow(/decodePassed must be true/);
		expect(() => validateAudioManifest(manifest)).toThrow(/normalization.sha256/);
	});
});
