/**
 * Filtro "Geographic Maps" na escolha de mapa (configuração da partida e
 * navegador de mapas), como os filtros do jogo ("Naval Maps", "Best for MP"):
 * os mapas de lugares reais do mod, marcados com a palavra-chave
 * "geographic" (tools/import_atlas_maps.py a escreve nos mapas gerados).
 * Fica antes de "All Maps".
 */
{
	const filters = MapFilters.prototype.Filters;
	if (!filters.some(filter => filter.Name == "geographic"))
	{
		const all = filters.findIndex(filter => filter.Name == "all");
		filters.splice(all == -1 ? filters.length : all, 0, {
			"Name": "geographic",
			"Title": translate("Geographic Maps"),
			"Description": translate("Maps of real places of the ancient world, with the relief, climate, flora and fauna of each region."),
			"Match": ["geographic"]
		});
	}
}
