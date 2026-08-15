import { describe, expect, it } from 'vitest';

import {
	validateLanguageInventory,
	validateManifestLanguagesAgainstInventory
} from './language-inventory';
import { AUDIO_MANIFEST } from './server/audio-manifest';
import { LANGUAGE_INVENTORY } from './server/language-inventory';

describe('language inventory contract', () => {
	it('locks the 10 proof languages to stable IDs and researched identifiers', () => {
		expect(
			LANGUAGE_INVENTORY.languages.map(({ id, glottocode, iso639_3, glottologLevel }) => ({
				id,
				glottocode,
				iso639_3,
				glottologLevel
			}))
		).toEqual([
			{ id: 'swe', glottocode: 'swed1254', iso639_3: 'swe', glottologLevel: 'language' },
			{ id: 'dan', glottocode: 'dani1285', iso639_3: 'dan', glottologLevel: 'language' },
			{ id: 'deu', glottocode: 'stan1295', iso639_3: 'deu', glottologLevel: 'language' },
			{ id: 'eng', glottocode: 'stan1293', iso639_3: 'eng', glottologLevel: 'language' },
			{ id: 'fin', glottocode: 'finn1318', iso639_3: 'fin', glottologLevel: 'language' },
			{ id: 'nob', glottocode: 'norw1259', iso639_3: 'nob', glottologLevel: 'dialect' },
			{ id: 'nld', glottocode: 'dutc1256', iso639_3: 'nld', glottologLevel: 'language' },
			{ id: 'fra', glottocode: 'stan1290', iso639_3: 'fra', glottologLevel: 'language' },
			{ id: 'spa', glottocode: 'stan1288', iso639_3: 'spa', glottologLevel: 'language' },
			{ id: 'rus', glottocode: 'russ1263', iso639_3: 'rus', glottologLevel: 'language' }
		]);
		expect(LANGUAGE_INVENTORY.source.version).toBe('5.3');
		expect(LANGUAGE_INVENTORY.languages.every((language) => language.varietyNotes.length > 0)).toBe(
			true
		);
	});

	it('resolves every live audio language and its display name', () => {
		expect(() =>
			validateManifestLanguagesAgainstInventory(AUDIO_MANIFEST.languages, LANGUAGE_INVENTORY)
		).not.toThrow();
		expect(
			LANGUAGE_INVENTORY.languages
				.filter((language) => language.audioVariety !== null)
				.map((language) => language.id)
		).toEqual(['swe', 'dan', 'deu', 'eng', 'fin']);
	});

	it('rejects duplicate app IDs', () => {
		const duplicate = structuredClone(LANGUAGE_INVENTORY);
		duplicate.languages[1].id = duplicate.languages[0].id;

		expect(() => validateLanguageInventory(duplicate)).toThrow('languages[1].id duplicates swe');
	});

	it('requires an explicit variety decision for every language', () => {
		const undocumented = structuredClone(LANGUAGE_INVENTORY);
		undocumented.languages[0].varietyNotes = [];

		expect(() => validateLanguageInventory(undocumented)).toThrow(
			'languages[0].varietyNotes must document the variety decision'
		);
	});

	it('rejects live languages that are absent or renamed in the inventory', () => {
		expect(() =>
			validateManifestLanguagesAgainstInventory([{ id: 'ita', name: 'Italian' }], LANGUAGE_INVENTORY)
		).toThrow('missing inventory language ita');
		expect(() =>
			validateManifestLanguagesAgainstInventory([{ id: 'swe', name: 'Svenska' }], LANGUAGE_INVENTORY)
		).toThrow('swe is named "Swedish" in the inventory but "Svenska" in the audio manifest');
	});
});
