import { validateLanguageInventory } from '$lib/language-inventory';

import rawInventory from './data/language-inventory.json';

export const LANGUAGE_INVENTORY = validateLanguageInventory(rawInventory);
