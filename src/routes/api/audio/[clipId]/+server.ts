import { error } from '@sveltejs/kit';

import { audioCache } from '$lib/server/audio-cache';
import { createAudioResponse } from '$lib/server/audio-response';
import { getAudioSource } from '$lib/server/audio-sources';

export async function GET({ params, request }) {
	const source = getAudioSource(params.clipId);
	if (!source) error(404, 'Unknown audio clip.');

	try {
		const cachedAudio = await audioCache.get(source);
		return createAudioResponse(cachedAudio.bytes, request.headers.get('range'), cachedAudio.status);
	} catch {
		error(502, 'The audio clip could not be cached from its pinned upstream source.');
	}
}
