import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import Page from './+page.svelte';

describe('development shell', () => {
	it('renders the project name and build identifier', () => {
		const { body, head } = render(Page);

		expect(head).toContain('<title>Language Identification Quiz</title>');
		expect(body).toContain('Language Identification Quiz');
		expect(body).toContain('poc-0');
	});
});
