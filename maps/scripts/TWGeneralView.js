/**
 * Batalha de campo: o jogador comanda o próprio general em primeira pessoa
 * (como os modos FPS de 30000k FPS e Mars Wars). A interface está em
 * gui/session/tw_general_view.js e manda os comandos "tw-general-*"
 * (simulation/helpers/ZZ_TWCommands.js).
 *
 * - Liga depois do posicionamento; desliga sozinho quando o general morre,
 *   o exército do jogador debanda (o general foge com ele) ou a batalha
 *   acaba. A batalha segue normal, no modo tático (RTS), até o fim.
 * - O general anda na direção pedida (WASD), corre (Shift), vira para onde
 *   o jogador olha e ataca o inimigo na mira ou à frente dele. No controle
 *   do jogador ele fica em "standground": luta com quem chega perto, mas
 *   não sai correndo atrás de ninguém.
 * - Ordens ao exército pelo general: avançar até o ponto da mira, carga
 *   contra o inimigo mais próximo, formar atrás do general, parar.
 */

/** Alcance extra para aceitar o alvo da mira (m) e cone do ataque à frente. */
var TW_GENERAL_TARGET_SLACK = 8;
var TW_GENERAL_FRONT_ARC = Math.PI / 3;
var TW_GENERAL_FRONT_RANGE = 6;
/** Distância da linha de "formar atrás do general" (m). */
var TW_GENERAL_RALLY_DISTANCE = 22;

Trigger.prototype.TWGeneralViewState = function(player)
{
	if (!this.twGeneralView)
		this.twGeneralView = {};
	if (!this.twGeneralView[player])
		this.twGeneralView[player] = { "active": false, "yaw": 0, "move": { "dx": 0, "dz": 0, "run": false }, "stance": undefined, "battalions": [] };
	return this.twGeneralView[player];
};

/** Por que o jogador não pode assumir o general agora ("" se pode). */
Trigger.prototype.TWGeneralViewBlocked = function(player)
{
	if (!this.twGenerals || !this.twGenerals[player])
		return "nogeneral";
	if (!this.TWGeneralAlive(player))
		return "dead";
	if (this.twFinished)
		return "finished";
	if (this.twFlight && this.twFlight.player == player)
		return "flight";
	if (this.twDeploy)
		return "deploy";
	return "";
};

Trigger.prototype.TWGeneralEntity = function(player)
{
	return this.twGenerals && this.twGenerals[player] ? this.twGenerals[player].ent : INVALID_ENTITY;
};

/** Liga ou desliga o controle direto do general. */
Trigger.prototype.TWGeneralSetActive = function(player, on, battalions)
{
	const state = this.TWGeneralViewState(player);
	const ent = this.TWGeneralEntity(player);
	const cmpUnitAI = Engine.QueryInterface(ent, IID_UnitAI);
	if (on && !this.TWGeneralViewBlocked(player))
	{
		if (!state.active)
		{
			state.active = true;
			state.stance = cmpUnitAI?.GetStanceName();
			cmpUnitAI?.SwitchToStance("standground");
			cmpUnitAI?.Stop(false);
			state.yaw = Engine.QueryInterface(ent, IID_Position)?.GetRotation().y || 0;
			state.move = { "dx": 0, "dz": 0, "run": false };
		}
		// Batalhões que recebem as ordens do general (a seleção ao assumir; vazio = todos).
		state.battalions = (battalions || []).filter(e => Engine.QueryInterface(e, IID_BattalionLeader) &&
			Engine.QueryInterface(e, IID_Ownership)?.GetOwner() == player);
		return;
	}
	this.TWGeneralRelease(player);
};

/** Devolve o general à IA da unidade (postura de antes, velocidade normal). */
Trigger.prototype.TWGeneralRelease = function(player)
{
	const state = this.TWGeneralViewState(player);
	if (!state.active)
		return;
	state.active = false;
	const ent = this.TWGeneralEntity(player);
	const cmpUnitAI = Engine.QueryInterface(ent, IID_UnitAI);
	if (cmpUnitAI && state.stance)
		cmpUnitAI.SwitchToStance(state.stance);
	Engine.QueryInterface(ent, IID_UnitMotion)?.SetSpeedMultiplier(1);
	state.move = { "dx": 0, "dz": 0, "run": false };
};

/** O general ainda está no controle do jogador? (desliga se não pode mais) */
Trigger.prototype.TWGeneralControlled = function(player)
{
	const state = this.TWGeneralViewState(player);
	if (!state.active)
		return false;
	if (this.TWGeneralViewBlocked(player))
	{
		this.TWGeneralRelease(player);
		return false;
	}
	return true;
};

Trigger.prototype.TWGeneralMove = function(player, dx, dz, run, yaw)
{
	if (!this.TWGeneralControlled(player))
		return;
	const state = this.TWGeneralViewState(player);
	const ent = this.TWGeneralEntity(player);
	if (isFinite(yaw))
		state.yaw = yaw;
	const cmpUnitAI = Engine.QueryInterface(ent, IID_UnitAI);
	const cmpUnitMotion = Engine.QueryInterface(ent, IID_UnitMotion);
	const len = Math.sqrt(dx * dx + dz * dz);
	if (len < 0.01)
	{
		if (state.move.dx || state.move.dz)
		{
			cmpUnitAI?.Stop(false);
			cmpUnitMotion?.SetSpeedMultiplier(1);
		}
		state.move = { "dx": 0, "dz": 0, "run": false };
		Engine.QueryInterface(ent, IID_Position)?.TurnTo(state.yaw);
		return;
	}
	dx /= len;
	dz /= len;
	state.move = { "dx": dx, "dz": dz, "run": !!run };
	cmpUnitMotion?.SetSpeedMultiplier(run ? cmpUnitMotion.GetRunMultiplier() : 1);
	const pos = this.TWPosition(ent);
	if (!pos)
		return;
	const mapSize = Engine.QueryInterface(SYSTEM_ENTITY, IID_Terrain).GetMapSize();
	const tx = Math.max(4, Math.min(mapSize - 4, pos.x + dx * 20));
	const tz = Math.max(4, Math.min(mapSize - 4, pos.y + dz * 20));
	cmpUnitAI?.Walk(tx, tz, false, false);
};

Trigger.prototype.TWGeneralLook = function(player, yaw)
{
	if (!this.TWGeneralControlled(player) || !isFinite(yaw))
		return;
	const state = this.TWGeneralViewState(player);
	state.yaw = yaw;
	if (state.move.dx || state.move.dz)
		return;
	const ent = this.TWGeneralEntity(player);
	// Lutando parado: não interrompe o golpe, só vira quando estiver livre.
	if (!this.TWIsBusy(ent))
		Engine.QueryInterface(ent, IID_Position)?.TurnTo(yaw);
};

/** Inimigo vivo e atacável pelo jogador. */
Trigger.prototype.TWGeneralHostile = function(player, target)
{
	if (!target || target == INVALID_ENTITY)
		return false;
	const owner = Engine.QueryInterface(target, IID_Ownership)?.GetOwner();
	const cmpHealth = Engine.QueryInterface(target, IID_Health);
	return owner !== undefined && owner > 0 && cmpHealth && cmpHealth.GetHitpoints() > 0 &&
		!!QueryPlayerIDInterface(player, IID_Diplomacy)?.IsEnemy(owner) && !!Engine.QueryInterface(target, IID_Position)?.IsInWorld();
};

Trigger.prototype.TWGeneralAttackRange = function(ent)
{
	const cmpAttack = Engine.QueryInterface(ent, IID_Attack);
	if (!cmpAttack)
		return 0;
	let range = 0;
	for (const type of cmpAttack.GetAttackTypes())
		range = Math.max(range, cmpAttack.GetRange(type)?.max || 0);
	return range;
};

/** Golpe: ataca o alvo da mira (perto o bastante) ou o inimigo mais perto à frente. */
Trigger.prototype.TWGeneralAttack = function(player, target, yaw)
{
	if (!this.TWGeneralControlled(player))
		return;
	const state = this.TWGeneralViewState(player);
	const ent = this.TWGeneralEntity(player);
	const pos = this.TWPosition(ent);
	if (!pos)
		return;
	if (isFinite(yaw))
		state.yaw = yaw;
	const range = this.TWGeneralAttackRange(ent);
	const cmpUnitAI = Engine.QueryInterface(ent, IID_UnitAI);
	const near = t => this.TWPosition(t)?.distanceTo(pos) <= range + TW_GENERAL_TARGET_SLACK;
	let chosen = this.TWGeneralHostile(player, target) && near(target) ? target : INVALID_ENTITY;
	if (chosen == INVALID_ENTITY)
	{
		const cmpRangeManager = Engine.QueryInterface(SYSTEM_ENTITY, IID_RangeManager);
		const enemies = cmpRangeManager.ExecuteQuery(ent, 0, Math.max(range, 2) + TW_GENERAL_FRONT_RANGE,
			QueryPlayerIDInterface(player, IID_Diplomacy).GetEnemies(), IID_Health, false);
		let best = Infinity;
		for (const other of enemies)
		{
			if (!this.TWGeneralHostile(player, other))
				continue;
			const p = this.TWPosition(other);
			const d = p.distanceTo(pos);
			const angle = Math.atan2(p.x - pos.x, p.y - pos.y);
			let diff = Math.abs(angle - state.yaw) % (2 * Math.PI);
			if (diff > Math.PI)
				diff = 2 * Math.PI - diff;
			if (diff <= TW_GENERAL_FRONT_ARC && d < best)
			{
				best = d;
				chosen = other;
			}
		}
	}
	if (chosen == INVALID_ENTITY)
	{
		Engine.QueryInterface(ent, IID_Position)?.TurnTo(state.yaw);
		return;
	}
	// Já luta com esse alvo: não recomeça o golpe.
	if (cmpUnitAI && cmpUnitAI.order && cmpUnitAI.order.type == "Attack" && cmpUnitAI.order.data.target == chosen)
		return;
	state.move = { "dx": 0, "dz": 0, "run": false };
	Engine.QueryInterface(ent, IID_UnitMotion)?.SetSpeedMultiplier(1);
	cmpUnitAI?.Attack(chosen, false, false, false);
};

/** Ordens ao exército dadas pelo general. */
Trigger.prototype.TWGeneralOrder = function(player, mode, x, z)
{
	if (!this.TWGeneralControlled(player))
		return;
	const state = this.TWGeneralViewState(player);
	const ent = this.TWGeneralEntity(player);
	let leaders = state.battalions.filter(e => Engine.QueryInterface(e, IID_BattalionLeader) &&
		Engine.QueryInterface(e, IID_Position)?.IsInWorld() && Engine.QueryInterface(e, IID_Ownership)?.GetOwner() == player);
	if (!leaders.length)
		leaders = this.TWLeadersOf(player);
	leaders = leaders.filter(e => !this.TWIsRouting(e));
	if (!leaders.length)
		return;
	const base = { "entities": leaders, "queued": false, "pushFront": false };
	const pos = this.TWPosition(ent);
	if (mode == "advance" && isFinite(x) && isFinite(z))
		ProcessCommand(player, Object.assign(base, { "type": "attack-walk", "x": x, "z": z,
			"targetClasses": { "attack": ["Unit", "Structure"] }, "allowCapture": false }));
	else if (mode == "charge")
	{
		const enemies = [];
		for (const other of QueryPlayerIDInterface(player, IID_Diplomacy).GetEnemies())
			if (other > 0)
				enemies.push(...this.TWLeadersOf(other).filter(e => !this.TWIsRouting(e)));
		if (enemies.length)
			ProcessCommand(player, Object.assign(base, { "type": "attack-group", "targets": enemies, "allowCapture": false }));
	}
	else if (mode == "rally" && pos)
	{
		const yaw = state.yaw;
		const back = new Vector2D(Math.sin(yaw), Math.cos(yaw)).mult(-TW_GENERAL_RALLY_DISTANCE);
		const mapSize = Engine.QueryInterface(SYSTEM_ENTITY, IID_Terrain).GetMapSize();
		const spot = Vector2D.add(pos, back);
		ProcessCommand(player, Object.assign(base, { "type": "walk",
			"x": Math.max(8, Math.min(mapSize - 8, spot.x)), "z": Math.max(8, Math.min(mapSize - 8, spot.y)), "angle": yaw }));
	}
	else if (mode == "hold")
		ProcessCommand(player, Object.assign(base, { "type": "stop" }));
};

/** Estado do general e do exército para a interface em primeira pessoa. */
Trigger.prototype.TWGetGeneralStatus = function(player)
{
	if (!this.twGenerals || !this.twGenerals[player])
		return null;
	const general = this.twGenerals[player];
	const ent = general.ent;
	const state = this.TWGeneralViewState(player);
	const blocked = this.TWGeneralViewBlocked(player);
	if (state.active && blocked)
		this.TWGeneralRelease(player);
	const cmpPosition = Engine.QueryInterface(ent, IID_Position);
	const inWorld = cmpPosition && cmpPosition.IsInWorld();
	const pos = inWorld ? cmpPosition.GetPosition() : null;
	const cmpHealth = Engine.QueryInterface(ent, IID_Health);
	const cmpIdentity = Engine.QueryInterface(ent, IID_Identity);
	const markers = [];
	const mark = (e, kind) => {
		const p = Engine.QueryInterface(e, IID_Position);
		if (!p || !p.IsInWorld())
			return;
		const v = p.GetPosition();
		const cmpLeader = Engine.QueryInterface(e, IID_BattalionLeader);
		const h = Engine.QueryInterface(e, IID_Health);
		markers.push({
			"ent": e, "kind": kind, "x": v.x, "y": v.y, "z": v.z,
			"name": Engine.QueryInterface(e, IID_Identity)?.GetGenericName() || "",
			"strength": cmpLeader ? cmpLeader.members.length + 1 : 0,
			"hp": h ? h.GetHitpoints() / h.GetMaxHitpoints() : 1,
			"routing": this.TWIsRouting(e),
			"ordered": state.battalions.indexOf(e) != -1
		});
	};
	for (const e of this.TWLeadersOf(player))
		mark(e, "ally");
	for (const other in this.twGenerals)
		if (+other != player && this.TWGeneralAlive(+other) && QueryPlayerIDInterface(player, IID_Diplomacy)?.IsEnemy(+other))
			mark(this.twGenerals[other].ent, "enemyGeneral");

	return {
		"ent": ent,
		"name": general.name || cmpIdentity?.GetGenericName() || "",
		"template": Engine.QueryInterface(SYSTEM_ENTITY, IID_TemplateManager).GetCurrentTemplateName(ent),
		"cavalry": !!cmpIdentity && cmpIdentity.HasClass("Cavalry"),
		"alive": this.TWGeneralAlive(player),
		"active": state.active,
		"blocked": blocked,
		"simTime": Engine.QueryInterface(SYSTEM_ENTITY, IID_Timer).GetTime(),
		"x": pos ? pos.x : 0, "y": pos ? pos.y : 0, "z": pos ? pos.z : 0,
		"yaw": inWorld ? cmpPosition.GetRotation().y : state.yaw,
		"hp": cmpHealth ? cmpHealth.GetHitpoints() : 0,
		"maxHp": cmpHealth ? cmpHealth.GetMaxHitpoints() : 1,
		"fighting": inWorld && this.TWIsBusy(ent),
		"ordered": state.battalions.length,
		"abilities": inWorld ? {
			"rally": Math.ceil(TWGeneralAbilityCooldown(ent, "rally") / 1000),
			"inspire": Math.ceil(TWGeneralAbilityCooldown(ent, "inspire") / 1000)
		} : {},
		"markers": markers
	};
};
