/**
 * Battle Mode: batalha personalizada no estilo Total War.
 *
 * - Cada lado escolhe a civilização, recebe um orçamento em ouro e compra
 *   batalhões do roster da civ (simulation/data/total_warfield/rosters/),
 *   pelos mesmos preços da campanha, até TW_CUSTOM_MAX_BATTALIONS. O general
 *   é escolhido à parte e não custa nada.
 * - A partida é a mesma batalha de campo da campanha: mapa
 *   maps/random/tw_battlefield (terreno e bioma escolhidos aqui) e trigger
 *   maps/scripts/TWFieldBattle.js, com fase de posicionamento, formações,
 *   moral e o "diretor" que comanda o exército inimigo. Perde quem tiver
 *   o exército destruído ou em debandada.
 * - Você é sempre o jogador 1 (sul) e o inimigo o 2 (norte).
 */

const g_BattleRosterPath = "simulation/data/total_warfield/rosters/";
const g_BattleMap = "maps/random/tw_battlefield";
const g_BattleBudgets = [1000, 2000, 3000, 4000, 6000, 8000, 12000, 16000];
const g_BattleDefaultBudget = 4000;
/** Limite de batalhões por exército, como no Total War. */
const g_BattleMaxBattalions = 20;
const g_BattleRowHeight = 40;
const g_BattleRowGap = 4;

/** Categorias dos rosters, na ordem da lista; o peso é para o exército aleatório. */
const g_BattleCategories = [
	{ "id": "infantry_melee", "name": markForTranslation("Melee Infantry"), "weight": 5 },
	{ "id": "infantry_ranged", "name": markForTranslation("Missile Infantry"), "weight": 3 },
	{ "id": "champion_infantry", "name": markForTranslation("Elite Infantry"), "weight": 1 },
	{ "id": "cavalry_melee", "name": markForTranslation("Melee Cavalry"), "weight": 2 },
	{ "id": "cavalry_ranged", "name": markForTranslation("Missile Cavalry"), "weight": 1.5 },
	{ "id": "champion_cavalry", "name": markForTranslation("Elite Cavalry"), "weight": 0.7 },
	{ "id": "chariot", "name": markForTranslation("Chariots"), "weight": 0.5 },
	{ "id": "elephant", "name": markForTranslation("War Elephants"), "weight": 0.5 },
	{ "id": "siege", "name": markForTranslation("Siege Engines"), "weight": 0.3 }
];

/** Terrenos de maps/random/tw_battlefield.js. */
const g_BattleTerrains = [
	{ "id": "random", "name": markForTranslation("Random"), "description": markForTranslation("Any of the battlefields below.") },
	{ "id": "plains", "name": markForTranslation("Plains"), "description": markForTranslation("Open ground with a few woods and gentle hills: room for cavalry to manoeuvre.") },
	{ "id": "forest", "name": markForTranslation("Forest"), "description": markForTranslation("Dense woods between the armies: ambushes, broken lines, little room for cavalry.") },
	{ "id": "hills", "name": markForTranslation("Hills"), "description": markForTranslation("High hills across the field: whoever holds the high ground has the advantage.") },
	{ "id": "river", "name": markForTranslation("River"), "description": markForTranslation("A river splits the field and can only be crossed at the fords.") },
	{ "id": "coast", "name": markForTranslation("Coast"), "description": markForTranslation("The sea covers one flank.") },
	{ "id": "pass", "name": markForTranslation("Mountain Pass"), "description": markForTranslation("Mountains on both flanks: a narrow front where numbers count for less.") },
	{ "id": "desert", "name": markForTranslation("Desert"), "description": markForTranslation("Sand and dunes, almost no trees.") }
];

var g_BattleModePage;

function init(data)
{
	return new Promise(closePageCallback => {
		g_BattleModePage = new BattleModePage(closePageCallback);
	});
}

class BattleModePage
{
	constructor(closePageCallback)
	{
		this.closePageCallback = closePageCallback;
		this.civData = loadCivData(true, false);
		this.rosters = {};
		this.categoryOrder = g_BattleCategories.map(category => category.id);
		this.categoryNames = {};
		for (const category of g_BattleCategories)
			this.categoryNames[category.id] = translate(category.name);
		this.civs = Engine.ListDirectoryFiles(g_BattleRosterPath, "*.json", false)
			.map(path => path.slice(g_BattleRosterPath.length, -".json".length))
			.filter(civ => this.civData[civ] && this.landUnits(civ).length)
			.sort((a, b) => this.civData[a].Name.localeCompare(this.civData[b].Name));

		// Lado 0 = você, lado 1 = inimigo.
		this.sides = [
			this.newSide(this.civs[0]),
			this.newSide(this.civs[1] || this.civs[0])
		];
		this.activeSide = 0;
		this.autoFill(1);

		this.setupBattlefield();
		this.setupControls();
		this.render();
	}

	newSide(civ)
	{
		return {
			"civ": civ,
			"budget": g_BattleDefaultBudget,
			"general": this.heroes(civ).length ? 0 : -1,
			"counts": {}
		};
	}

	// ------------------------------------------------ rosters

	roster(civ)
	{
		if (this.rosters[civ] === undefined)
		{
			const path = g_BattleRosterPath + civ + ".json";
			this.rosters[civ] = Engine.FileExists(path) ? Engine.ReadJSONFile(path) : null;
		}
		return this.rosters[civ];
	}

	/** Batalhões de terra do roster (sem navios), na ordem das categorias. */
	landUnits(civ)
	{
		const roster = this.roster(civ);
		if (!roster)
			return [];
		const order = this.categoryOrder;
		return roster.units
			.filter(unit => order.indexOf(unit.category) != -1 && Engine.TemplateExists(unit.template))
			.sort((a, b) => order.indexOf(a.category) - order.indexOf(b.category) || a.cost - b.cost);
	}

	heroes(civ)
	{
		return (this.roster(civ)?.heroes || []).filter(hero => Engine.TemplateExists(hero.template));
	}

	// ------------------------------------------------ campo de batalha

	setupBattlefield()
	{
		const terrainList = Engine.GetGUIObjectByName("terrainList");
		terrainList.list = g_BattleTerrains.map(terrain => translate(terrain.name));
		terrainList.list_data = g_BattleTerrains.map(terrain => terrain.id);
		terrainList.onSelectionChange = () => {
			const terrain = g_BattleTerrains[terrainList.selected];
			Engine.GetGUIObjectByName("terrainDescription").caption = terrain ? translate(terrain.description) : "";
		};
		terrainList.selected = 0;

		// Os biomas aceitos pelo mapa (SupportedBiomes de tw_battlefield.json).
		const settings = new GameSettings().init();
		settings.map.setType("random");
		settings.map.selectMap(g_BattleMap);
		const biomes = settings.biome.getAvailableBiomeData()
			.filter(Boolean)
			.sort((a, b) => translate(a.Title).localeCompare(translate(b.Title)));
		const biomeSelect = Engine.GetGUIObjectByName("biomeSelect");
		biomeSelect.list = [translateWithContext("biome", "Random")].concat(biomes.map(biome => translate(biome.Title)));
		biomeSelect.list_data = ["random"].concat(biomes.map(biome => biome.Id));
		biomeSelect.selected = 0;

		const enemyStance = Engine.GetGUIObjectByName("enemyStance");
		enemyStance.list = [translate("Attacks"), translate("Defends its position")];
		enemyStance.list_data = ["attack", "defend"];
		enemyStance.selected = 0;
	}

	// ------------------------------------------------ controles

	setupControls()
	{
		Engine.GetGUIObjectByName("tabPlayer").onPress = () => this.selectSide(0);
		Engine.GetGUIObjectByName("tabEnemy").onPress = () => this.selectSide(1);

		const civSelect = Engine.GetGUIObjectByName("civSelect");
		civSelect.list = this.civs.map(civ => this.civData[civ].Name);
		civSelect.list_data = this.civs;
		civSelect.onSelectionChange = () => {
			const side = this.sides[this.activeSide];
			const civ = this.civs[civSelect.selected];
			if (!civ || civ == side.civ)
				return;
			side.civ = civ;
			side.counts = {};
			side.general = this.heroes(civ).length ? 0 : -1;
			if (this.activeSide == 1)
				this.autoFill(1);
			this.render();
		};

		const budgetSelect = Engine.GetGUIObjectByName("budgetSelect");
		budgetSelect.list = g_BattleBudgets.map(budget => sprintf(translate("%(gold)s gold"), { "gold": budget }));
		budgetSelect.list_data = g_BattleBudgets;
		budgetSelect.onSelectionChange = () => {
			const side = this.sides[this.activeSide];
			const budget = g_BattleBudgets[budgetSelect.selected];
			if (budget === undefined || budget == side.budget)
				return;
			side.budget = budget;
			// Ao reduzir o orçamento, dispensa batalhões até caber.
			this.trimToBudget(side);
			if (this.activeSide == 1)
				this.autoFill(1);
			this.render();
		};

		const generalSelect = Engine.GetGUIObjectByName("generalSelect");
		generalSelect.onSelectionChange = () => {
			const side = this.sides[this.activeSide];
			const index = generalSelect.list_data[generalSelect.selected];
			if (index === undefined || index == side.general)
				return;
			side.general = index;
			this.render();
		};

		Engine.GetGUIObjectByName("autoFillButton").onPress = () => {
			this.autoFill(this.activeSide);
			this.render();
		};
		Engine.GetGUIObjectByName("clearButton").onPress = () => {
			this.sides[this.activeSide].counts = {};
			this.render();
		};

		// Duas colunas: as linhas pares à esquerda, as ímpares à direita.
		for (let i = 0; i < this.rowCount(); ++i)
		{
			const top = Math.floor(i / 2) * (g_BattleRowHeight + g_BattleRowGap);
			Engine.GetGUIObjectByName("unitRow[" + i + "]").size = i % 2 ?
				"50%+3 " + top + " 100% " + (top + g_BattleRowHeight) :
				"0 " + top + " 50%-3 " + (top + g_BattleRowHeight);
			Engine.GetGUIObjectByName("unitMinus[" + i + "]").onPress = () => this.changeCount(i, -1);
			Engine.GetGUIObjectByName("unitPlus[" + i + "]").onPress = () => this.changeCount(i, +1);
		}

		Engine.GetGUIObjectByName("backButton").onPress = () => this.closePageCallback({
			[Engine.openRequest]: { "page": "page_pregame.xml" }
		});
		Engine.GetGUIObjectByName("startButton").onPress = () => this.startBattle();
	}

	rowCount()
	{
		let count = 0;
		while (Engine.TryGetGUIObjectByName("unitRow[" + count + "]"))
			++count;
		return count;
	}

	selectSide(side)
	{
		this.activeSide = side;
		this.render();
	}

	// ------------------------------------------------ exército

	spent(side)
	{
		return this.landUnits(side.civ).reduce((sum, unit) => sum + unit.cost * (side.counts[unit.key] || 0), 0);
	}

	battalions(side)
	{
		return Object.keys(side.counts).reduce((sum, key) => sum + side.counts[key], 0);
	}

	soldiers(side)
	{
		return this.landUnits(side.civ).reduce((sum, unit) => sum + unit.size * (side.counts[unit.key] || 0), 0);
	}

	canBuy(side, unit)
	{
		return this.battalions(side) < g_BattleMaxBattalions && this.spent(side) + unit.cost <= side.budget;
	}

	changeCount(row, delta)
	{
		const side = this.sides[this.activeSide];
		const unit = this.landUnits(side.civ)[row];
		if (!unit || delta > 0 && !this.canBuy(side, unit))
			return;
		side.counts[unit.key] = Math.max(0, (side.counts[unit.key] || 0) + delta);
		if (!side.counts[unit.key])
			delete side.counts[unit.key];
		this.render();
	}

	trimToBudget(side)
	{
		const units = this.landUnits(side.civ).slice().sort((a, b) => b.cost - a.cost);
		while (this.spent(side) > side.budget)
		{
			const unit = units.find(u => side.counts[u.key] > 0);
			if (!unit)
				break;
			if (!--side.counts[unit.key])
				delete side.counts[unit.key];
		}
	}

	/**
	 * Exército aleatório equilibrado: mais infantaria, alguma cavalaria,
	 * poucos campeões, elefantes e cerco; e um general ao acaso.
	 */
	autoFill(sideIndex)
	{
		const side = this.sides[sideIndex];
		side.counts = {};
		const heroes = this.heroes(side.civ);
		side.general = heroes.length ? Math.floor(Math.random() * heroes.length) : -1;
		const weightOf = unit => g_BattleCategories.find(category => category.id == unit.category)?.weight || 1;
		const units = this.landUnits(side.civ);
		for (let guard = 0; guard < 200; ++guard)
		{
			const options = units.filter(unit => this.canBuy(side, unit));
			if (!options.length)
				break;
			const total = options.reduce((sum, unit) => sum + weightOf(unit), 0);
			let roll = Math.random() * total;
			const pick = options.find(unit => (roll -= weightOf(unit)) < 0) || options[0];
			side.counts[pick.key] = (side.counts[pick.key] || 0) + 1;
		}
	}

	// ------------------------------------------------ desenho

	unitTooltip(unit)
	{
		const stats = unit.stats || {};
		const lines = [
			setStringTags(translate(unit.name), { "font": "sans-bold-16" }) +
				(unit.specificName ? " (" + translate(unit.specificName) + ")" : ""),
			sprintf(translate("%(category)s · %(size)s soldiers · %(cost)s gold"), {
				"category": this.categoryNames[unit.category] || unit.category,
				"size": unit.size,
				"cost": unit.cost
			}),
			sprintf(translate("Health %(hp)s · Armor %(armor)s · Speed %(speed)s"), {
				"hp": Math.round(stats.hp || 0),
				"armor": stats.armor || 0,
				"speed": stats.speed || 0
			})
		];
		if (stats.melee)
			lines.push(sprintf(translate("Melee attack %(damage)s"), { "damage": stats.melee }));
		if (stats.ranged)
			lines.push(sprintf(translate("Ranged attack %(damage)s, range %(range)s m"), { "damage": stats.ranged, "range": stats.range }));
		const abilities = [];
		if (unit.charge)
			abilities.push(translate("charge"));
		if (unit.brace)
			abilities.push(translate("brace against cavalry"));
		if (unit.stealth)
			abilities.push(translate("hide"));
		for (const formation of unit.formations || [])
			abilities.push(translate(formation));
		if (abilities.length)
			lines.push(sprintf(translate("Abilities: %(list)s"), { "list": abilities.join(", ") }));
		return lines.join("\n");
	}

	render()
	{
		const side = this.sides[this.activeSide];

		Engine.GetGUIObjectByName("tabPlayer").sprite = this.activeSide == 0 ? "StoneButtonGlow" : "StoneButton";
		Engine.GetGUIObjectByName("tabEnemy").sprite = this.activeSide == 1 ? "StoneButtonGlow" : "StoneButton";

		const civSelect = Engine.GetGUIObjectByName("civSelect");
		if (civSelect.selected != this.civs.indexOf(side.civ))
			civSelect.selected = this.civs.indexOf(side.civ);
		const budgetSelect = Engine.GetGUIObjectByName("budgetSelect");
		if (budgetSelect.selected != g_BattleBudgets.indexOf(side.budget))
			budgetSelect.selected = g_BattleBudgets.indexOf(side.budget);

		// Generais da civ; o índice no roster vai em list_data.
		const heroes = this.heroes(side.civ);
		const generalSelect = Engine.GetGUIObjectByName("generalSelect");
		generalSelect.list = [translate("No general")].concat(heroes.map(hero => translate(hero.name)));
		generalSelect.list_data = [-1].concat(heroes.map((hero, i) => i));
		generalSelect.selected = side.general + 1;

		const spent = this.spent(side);
		Engine.GetGUIObjectByName("budgetText").caption = sprintf(
			translate("Gold spent: %(spent)s / %(budget)s    Battalions: %(battalions)s / %(max)s    Soldiers: %(soldiers)s"), {
				"spent": spent,
				"budget": side.budget,
				"battalions": this.battalions(side),
				"max": g_BattleMaxBattalions,
				"soldiers": this.soldiers(side)
			});
		Engine.GetGUIObjectByName("budgetBar").size = "0 0 " + Math.min(100, Math.round(spent / side.budget * 100)) + "% 100%";

		const units = this.landUnits(side.civ);
		for (let i = 0; i < this.rowCount(); ++i)
		{
			const unit = units[i];
			const row = Engine.GetGUIObjectByName("unitRow[" + i + "]");
			row.hidden = !unit;
			if (!unit)
				continue;
			const count = side.counts[unit.key] || 0;
			row.tooltip = this.unitTooltip(unit);
			row.sprite = count ? "color: 215 170 80 40" : "color: 255 255 255 10";
			Engine.GetGUIObjectByName("unitIcon[" + i + "]").sprite = unit.icon ? "stretched:session/portraits/" + unit.icon : "";
			Engine.GetGUIObjectByName("unitName[" + i + "]").caption = translate(unit.name);
			Engine.GetGUIObjectByName("unitInfo[" + i + "]").caption = sprintf(translate("%(category)s · %(size)s soldiers"), {
				"category": this.categoryNames[unit.category] || unit.category,
				"size": unit.size
			});
			Engine.GetGUIObjectByName("unitCost[" + i + "]").caption = sprintf(translate("%(cost)s gold"), { "cost": unit.cost });
			Engine.GetGUIObjectByName("unitCount[" + i + "]").caption = String(count);
			Engine.GetGUIObjectByName("unitMinus[" + i + "]").enabled = count > 0;
			Engine.GetGUIObjectByName("unitPlus[" + i + "]").enabled = this.canBuy(side, unit);
		}

		this.renderStatus();
	}

	renderStatus()
	{
		const problem = this.getProblem();
		Engine.GetGUIObjectByName("statusText").caption = problem ? coloredText(problem, "255 150 110") : "";
		Engine.GetGUIObjectByName("startButton").enabled = !problem;
	}

	getProblem()
	{
		if (!this.civs.length)
			return translate("No civilisation has a battalion roster.");
		if (!this.battalions(this.sides[0]))
			return translate("Your army has no battalions.");
		if (!this.battalions(this.sides[1]))
			return translate("The enemy army has no battalions.");
		return undefined;
	}

	// ------------------------------------------------ início da partida

	/**
	 * Exército no formato de settings.TotalWarfield.armies: um item por
	 * batalhão, completo e sem experiência; as máquinas de cerco do mesmo
	 * tipo vão juntas ("strength" = número de máquinas).
	 */
	armyFor(side, playerID)
	{
		const army = [];
		for (const unit of this.landUnits(side.civ))
		{
			const count = side.counts[unit.key] || 0;
			if (!count)
				continue;
			if (unit.category == "siege")
			{
				army.push({
					"id": "custom_" + playerID + "_" + unit.key,
					"template": unit.template,
					"strength": unit.size * count,
					"siege": true
				});
				continue;
			}
			for (let i = 0; i < count; ++i)
				army.push({
					"id": "custom_" + playerID + "_" + unit.key + "_" + i,
					"template": unit.template,
					"strength": unit.size,
					"xp": 0
				});
		}
		return army;
	}

	generalFor(side, playerID)
	{
		const hero = this.heroes(side.civ)[side.general];
		return hero ? { "id": "custom_general_" + playerID, "template": hero.template, "name": translate(hero.name) } : undefined;
	}

	startBattle()
	{
		if (this.getProblem())
			return;

		const terrainList = Engine.GetGUIObjectByName("terrainList");
		const biomeSelect = Engine.GetGUIObjectByName("biomeSelect");
		const enemyStance = Engine.GetGUIObjectByName("enemyStance");

		const gameSettings = new GameSettings().init();
		gameSettings.map.setType("random");
		gameSettings.map.selectMap(g_BattleMap);
		// Como na campanha: exércitos grandes precisam de mais campo.
		const soldiers = this.soldiers(this.sides[0]) + this.soldiers(this.sides[1]);
		gameSettings.mapSize.setSize(soldiers > 400 ? 256 : 192);
		gameSettings.biome.setBiome(biomeSelect.list_data[biomeSelect.selected] || "random");
		gameSettings.playerCount.setNb(2);
		gameSettings.playerCiv.setValue(0, this.sides[0].civ);
		gameSettings.playerCiv.setValue(1, this.sides[1].civ);
		gameSettings.nomad.setEnabled(false);
		// Sem condições de vitória do jogo: o trigger decide (exército
		// destruído ou em debandada), como nas batalhas da campanha.
		gameSettings.victoryConditions.fromList([]);

		const playerGeneral = this.generalFor(this.sides[0], 1);
		gameSettings.totalWarfield.setValue({
			"terrain": terrainList.list_data[terrainList.selected] || "random",
			"armies": {
				"1": this.armyFor(this.sides[0], 1),
				"2": this.armyFor(this.sides[1], 2)
			},
			"generals": {
				"1": playerGeneral,
				"2": this.generalFor(this.sides[1], 2)
			},
			// O exército inimigo é comandado pelo diretor do trigger.
			"ai": [2],
			// Na defensiva, o inimigo espera em posição até você se aproximar.
			"defender": enemyStance.list_data[enemyStance.selected] == "defend" ? 2 : undefined
		});

		// Visão em primeira pessoa do general (gui/session/tw_general_view.js):
		// o motor só lê a configuração da câmera no começo da partida.
		if (playerGeneral)
			twGeneralViewApplyConfig(twGeneralViewEye(playerGeneral.template));
		else
			twGeneralViewRestoreConfig();

		const playerAssignments = {
			"local": {
				"player": 1,
				"name": Engine.ConfigDB_GetValue("user", "playername.singleplayer") || Engine.GetSystemUsername()
			}
		};
		gameSettings.launchGame(playerAssignments, true);

		this.closePageCallback({
			[Engine.openRequest]: {
				"page": "page_loading.xml",
				"argument": {
					"attribs": gameSettings.finalizedAttributes,
					"playerAssignments": playerAssignments
				}
			}
		});
	}
}
