/**
 * Bonuses of the Germanic civs that need game logic (the others are auras and technologies):
 *
 * Cimbri (cimb)
 * - Furor Teutonicus (civ bonus): the first strike of a champion against each enemy deals +15% damage.
 * Suebi (sueb)
 * - Cuneus (civ bonus): the first strike of a soldier in formation against each enemy deals +15% damage.
 * - Suebian Confederation (team bonus): −5% training time for each civic center, up to −40%.
 * - Germanic Ambush (team bonus): +10% damage against units that flee, gather or build.
 * - Holding the Manes (technology sueb/mane_support): infantry in a formation with cavalry +10% speed.
 * - Uriga Infantry (technology sueb/uriga_infantry): each trained cavalry unit brings a random light
 *   infantry unit at half its cost.
 * Cherusci (cher)
 * - Comitatus (civ bonus): each trained hero brings 10 light infantry, who guard the hero.
 * - Seers (civ bonus): players with a priest see the enemy temples, priests and heroes.
 * - Vow of the Beard and Hair (technology cher/beard_vow): ranks 50% faster after the first kill.
 */
const GERMANIC_TICK = 2000;                     // ms
const GERMANIC_SEER_TICKS = 3;                  // enemies looked up every 3 ticks
const GERMANIC_FIRST_STRIKE = 1.15;
const GERMANIC_AMBUSH = 1.1;
const GERMANIC_MAX_CENTRES = 8;
const GERMANIC_RETINUE = ["units/cher/infantry_spearman_b", "units/cher/infantry_javelineer_b"];
const GERMANIC_RETINUE_SIZE = 10;
const GERMANIC_URIGA = ["units/sueb/infantry_spearman_b", "units/sueb/infantry_javelineer_b", "units/sueb/infantry_archer_b"];

function GermanicBonuses() {}

GermanicBonuses.prototype.Schema = "<a:component type='system'/><empty/>";

GermanicBonuses.prototype.Init = function()
{
	this.ticks = 0;
	this.lastTarget = {};         // attacker -> last enemy hit
	this.vow = {};                // units that killed their first enemy with the vow technology
	this.centres = {};            // player -> civic centers at the last count
	this.horseMates = {};         // infantry with the speed bonus of sueb/mane_support
	this.seen = {};               // player -> enemy entities whose place the seers see
};

GermanicBonuses.prototype.OnGlobalInitGame = function()
{
	if (this.PlayersOf("cimb").length || this.PlayersOf("sueb").length || this.PlayersOf("cher").length)
		Engine.QueryInterface(SYSTEM_ENTITY, IID_Timer).SetInterval(SYSTEM_ENTITY, IID_GermanicBonuses, "Tick", GERMANIC_TICK, GERMANIC_TICK, null);
};

GermanicBonuses.prototype.PlayersOf = function(civ)
{
	const cmpPlayerManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_PlayerManager);
	const players = [];
	for (let i = 1; i < cmpPlayerManager.GetNumPlayers(); ++i)
		if (QueryPlayerIDInterface(i, IID_Identity)?.GetCiv() == civ && QueryPlayerIDInterface(i)?.IsActive())
			players.push(i);
	return players;
};

GermanicBonuses.prototype.CivOf = function(player)
{
	return player > 0 ? QueryPlayerIDInterface(player, IID_Identity)?.GetCiv() : undefined;
};

GermanicBonuses.prototype.HasTech = function(player, tech)
{
	return !!QueryPlayerIDInterface(player, IID_TechnologyManager)?.IsTechnologyResearched(tech);
};

/** Whether the player has a team bonus of the civ: plays it or is a mutual ally of someone who does. */
GermanicBonuses.prototype.InTeamOf = function(player, civ)
{
	return this.PlayersOf(civ).some(p => p == player || QueryPlayerIDInterface(p, IID_Diplomacy)?.IsMutualAlly(player));
};

GermanicBonuses.prototype.Tick = function()
{
	++this.ticks;
	this.UpdateConfederation();
	for (const player of this.PlayersOf("sueb"))
		if (this.HasTech(player, "sueb/mane_support"))
			this.UpdateHorseMates(player);
	if (this.ticks % GERMANIC_SEER_TICKS == 0)
		this.UpdateSeers();
};

GermanicBonuses.prototype.UpdateConfederation = function()
{
	const cmpPlayerManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_PlayerManager);
	const cmpRangeManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_RangeManager);
	const cmpModifiersManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_ModifiersManager);
	const active = this.PlayersOf("sueb").length > 0;
	for (let player = 1; player < cmpPlayerManager.GetNumPlayers(); ++player)
	{
		let count = 0;
		if (active && this.InTeamOf(player, "sueb"))
			for (const ent of cmpRangeManager.GetEntitiesByPlayer(player))
				if (Engine.QueryInterface(ent, IID_Identity)?.HasClass("CivilCentre") && !Engine.QueryInterface(ent, IID_Foundation))
					++count;
		count = Math.min(count, GERMANIC_MAX_CENTRES);
		if ((this.centres[player] || 0) === count)
			continue;
		this.centres[player] = count;
		const playerEnt = cmpPlayerManager.GetPlayerByID(player);
		cmpModifiersManager.RemoveAllModifiers("sueb/confederation", playerEnt);
		if (count)
			cmpModifiersManager.AddModifiers("sueb/confederation", {
				"Cost/BuildTime": [{ "affects": ["Unit"], "multiply": 1 - 0.05 * count }]
			}, playerEnt);
	}
};

/** Infantry of the player in formations with cavalry: speed bonus on, the others: off. */
GermanicBonuses.prototype.UpdateHorseMates = function(player)
{
	const cmpRangeManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_RangeManager);
	const cmpModifiersManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_ModifiersManager);
	const formations = {};        // controller -> has cavalry
	const changed = new Set();
	for (const ent of cmpRangeManager.GetEntitiesByPlayer(player))
	{
		if (!Engine.QueryInterface(ent, IID_Identity)?.HasClass("Infantry"))
			continue;
		const cmpUnitAI = Engine.QueryInterface(ent, IID_UnitAI);
		if (!cmpUnitAI)
			continue;
		const controller = cmpUnitAI.GetFormationController();
		let mounted = false;
		if (controller && controller != INVALID_ENTITY)
		{
			if (formations[controller] === undefined)
				formations[controller] = (Engine.QueryInterface(controller, IID_Formation)?.GetMembers() || []).some(
					member => Engine.QueryInterface(member, IID_Identity)?.HasClass("Cavalry"));
			mounted = formations[controller];
		}
		if (mounted == !!this.horseMates[ent])
			continue;
		if (mounted)
		{
			this.horseMates[ent] = true;
			cmpModifiersManager.AddModifiers("sueb/mane_support", {
				"UnitMotion/WalkSpeed": [{ "affects": ["Infantry"], "multiply": 1.1 }]
			}, ent);
		}
		else
		{
			delete this.horseMates[ent];
			cmpModifiersManager.RemoveAllModifiers("sueb/mane_support", ent);
		}
		if (controller && controller != INVALID_ENTITY)
			changed.add(controller);
	}
	// the speed of a formation is the one of its slowest member, computed when it is formed
	for (const controller of changed)
		Engine.QueryInterface(controller, IID_Formation)?.ComputeMotionParameters();
};

/** The seers use the vision sharing of the spies, without cost and while the player has a priest. */
GermanicBonuses.prototype.UpdateSeers = function()
{
	const cmpRangeManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_RangeManager);
	const numPlayers = Engine.QueryInterface(SYSTEM_ENTITY, IID_PlayerManager).GetNumPlayers();
	const seers = this.PlayersOf("cher").filter(player => cmpRangeManager.GetEntitiesByPlayer(player).some(
		ent => Engine.QueryInterface(ent, IID_Identity)?.HasClass("Healer")));
	for (const player of new Set([...seers, ...Object.keys(this.seen).map(Number)]))
	{
		const now = {};
		if (seers.indexOf(player) != -1)
			for (let enemy = 1; enemy < numPlayers; ++enemy)
			{
				if (!QueryPlayerIDInterface(player, IID_Diplomacy)?.IsEnemy(enemy))
					continue;
				for (const ent of cmpRangeManager.GetEntitiesByPlayer(enemy))
				{
					const cmpIdentity = Engine.QueryInterface(ent, IID_Identity);
					if (cmpIdentity && (cmpIdentity.HasClass("Temple") || cmpIdentity.HasClass("Healer") || cmpIdentity.HasClass("Hero")) &&
						!Engine.QueryInterface(ent, IID_Foundation))
						now[ent] = true;
				}
			}
		const before = this.seen[player] || {};
		for (const ent in before)
			if (!now[ent])
				this.ShareVision(+ent, player, false);
		for (const ent in now)
			if (!before[ent])
				this.ShareVision(+ent, player, true);
		if (Object.keys(now).length)
			this.seen[player] = now;
		else
			delete this.seen[player];
	}
};

GermanicBonuses.prototype.ShareVision = function(ent, player, add)
{
	const cmpVisionSharing = Engine.QueryInterface(ent, IID_VisionSharing);
	if (!cmpVisionSharing)
		return;
	const id = "seers" + player;
	if (add)
	{
		if (!cmpVisionSharing.spies)
			cmpVisionSharing.spies = new Map();
		cmpVisionSharing.spies.set(id, player);
		cmpVisionSharing.Activate();
	}
	else if (cmpVisionSharing.spies)
		cmpVisionSharing.spies.delete(id);
	cmpVisionSharing.CheckVisionSharings();
};

/** Creates units of the player around another one of their units. Returns the new entities. */
GermanicBonuses.prototype.SpawnAround = function(ent, player, templates)
{
	const cmpPosition = Engine.QueryInterface(ent, IID_Position);
	if (!cmpPosition || !cmpPosition.IsInWorld())
		return [];
	const pos = cmpPosition.GetPosition2D();
	return templates.map((template, i) => {
		const unit = Engine.AddEntity(template);
		const angle = 2 * Math.PI * i / templates.length;
		const cmpNewPosition = Engine.QueryInterface(unit, IID_Position);
		cmpNewPosition.JumpTo(pos.x + 4 * Math.cos(angle), pos.y + 4 * Math.sin(angle));
		cmpNewPosition.SetYRotation(cmpPosition.GetRotation().y);
		Engine.QueryInterface(unit, IID_Ownership).SetOwner(player);
		return unit;
	});
};

GermanicBonuses.prototype.OnGlobalTrainingFinished = function(msg)
{
	const civ = this.CivOf(msg.owner);
	if (civ == "cher")
	{
		for (const ent of msg.entities)
		{
			if (!Engine.QueryInterface(ent, IID_Identity)?.HasClass("Hero"))
				continue;
			const retinue = [];
			for (let i = 0; i < GERMANIC_RETINUE_SIZE; ++i)
				retinue.push(GERMANIC_RETINUE[i % GERMANIC_RETINUE.length]);
			for (const unit of this.SpawnAround(ent, msg.owner, retinue))
				Engine.QueryInterface(unit, IID_UnitAI)?.Guard(ent, false);
		}
		return;
	}
	if (civ != "sueb" || !this.HasTech(msg.owner, "sueb/uriga_infantry"))
		return;
	const cmpPlayer = QueryPlayerIDInterface(msg.owner);
	for (const ent of msg.entities)
	{
		const cmpIdentity = Engine.QueryInterface(ent, IID_Identity);
		if (!cmpIdentity || !cmpIdentity.HasClass("Cavalry") || cmpIdentity.HasClass("Hero") ||
			!Engine.QueryInterface(ent, IID_Position)?.IsInWorld() ||
			cmpPlayer.GetPopulationCount() + 1 > cmpPlayer.GetPopulationLimit())
			continue;
		const name = pickRandom(GERMANIC_URIGA);
		const template = Engine.QueryInterface(SYSTEM_ENTITY, IID_TemplateManager).GetTemplate(name);
		const cost = {};
		for (const res in template.Cost.Resources)
			cost[res] = Math.floor(ApplyValueModificationsToTemplate("Cost/Resources/" + res, +template.Cost.Resources[res], msg.owner, template) / 2);
		if (cmpPlayer.GetNeededResources(cost))
			continue;
		cmpPlayer.TrySubtractResources(cost);
		this.SpawnAround(ent, msg.owner, [name]);
	}
};

/** Multiplier for the damage an entity takes. */
GermanicBonuses.prototype.DamageMultiplier = function(target, attacker, attackerOwner)
{
	const cmpAttacker = Engine.QueryInterface(attacker, IID_Identity);
	if (!cmpAttacker || !cmpAttacker.HasClass("Unit"))
		return 1;
	let multiplier = 1;
	const civ = this.CivOf(attackerOwner);
	if (civ == "cimb" || civ == "sueb")
	{
		const first = this.lastTarget[attacker] !== target;
		this.lastTarget[attacker] = target;
		if (first && (civ == "cimb" && cmpAttacker.HasClass("Champion") ||
			civ == "sueb" && cmpAttacker.HasClass("Soldier") && Engine.QueryInterface(attacker, IID_UnitAI)?.IsFormationMember()))
			multiplier *= GERMANIC_FIRST_STRIKE;
	}
	const cmpUnitAI = Engine.QueryInterface(target, IID_UnitAI);
	if (cmpUnitAI && /\.(FLEEING|GATHER|REPAIR)/.test(cmpUnitAI.GetCurrentState()) && this.InTeamOf(attackerOwner, "sueb"))
		multiplier *= GERMANIC_AMBUSH;
	return multiplier;
};

GermanicBonuses.prototype.AddVow = function(ent)
{
	this.vow[ent] = true;
	Engine.QueryInterface(SYSTEM_ENTITY, IID_ModifiersManager).AddModifiers("cher/beard_vow", {
		"Promotion/RequiredXp": [{ "affects": ["Unit"], "multiply": 2 / 3 }]
	}, ent);
};

GermanicBonuses.prototype.UnitKilled = function(attacker, attackerOwner, victim)
{
	if (this.vow[attacker] || this.CivOf(attackerOwner) != "cher" || !this.HasTech(attackerOwner, "cher/beard_vow"))
		return;
	const cmpVictim = Engine.QueryInterface(victim, IID_Identity);
	if (cmpVictim?.HasClass("Unit") && !cmpVictim.HasClass("Animal") && Engine.QueryInterface(attacker, IID_Promotion))
		this.AddVow(attacker);
};

GermanicBonuses.prototype.OnGlobalEntityRenamed = function(msg)
{
	if (this.vow[msg.entity])
	{
		delete this.vow[msg.entity];
		this.AddVow(msg.newentity);
	}
	if (this.lastTarget[msg.entity] !== undefined)
	{
		this.lastTarget[msg.newentity] = this.lastTarget[msg.entity];
		delete this.lastTarget[msg.entity];
	}
};

GermanicBonuses.prototype.OnGlobalOwnershipChanged = function(msg)
{
	if (msg.to != INVALID_PLAYER)
		return;
	delete this.lastTarget[msg.entity];
	delete this.vow[msg.entity];
	delete this.horseMates[msg.entity];
	for (const player in this.seen)
		delete this.seen[player][msg.entity];
};

Engine.RegisterSystemComponentType(IID_GermanicBonuses, "GermanicBonuses", GermanicBonuses);

{
	const germanicKilledBy = Health.prototype.KilledBy;
	Health.prototype.KilledBy = function(attacker, attackerOwner)
	{
		germanicKilledBy.call(this, attacker, attackerOwner);
		if (attacker && attacker != INVALID_ENTITY)
			Engine.QueryInterface(SYSTEM_ENTITY, IID_GermanicBonuses)?.UnitKilled(attacker, attackerOwner, this.entity);
	};

	const germanicTakeDamage = Health.prototype.TakeDamage;
	Health.prototype.TakeDamage = function(amount, attacker, attackerOwner)
	{
		if (amount > 0 && attacker && attacker != INVALID_ENTITY && attackerOwner > 0)
			amount *= Engine.QueryInterface(SYSTEM_ENTITY, IID_GermanicBonuses)?.DamageMultiplier(this.entity, attacker, attackerOwner) ?? 1;
		return germanicTakeDamage.call(this, amount, attacker, attackerOwner);
	};
}
