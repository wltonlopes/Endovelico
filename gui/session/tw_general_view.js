/**
 * Batalha de campo da campanha: o general em primeira pessoa (como os modos
 * FPS de 30000k FPS e Mars Wars). Interface em
 * session_objects/tw_general_view.xml; simulação em
 * maps/scripts/TWGeneralView.js (comandos "tw-general-*").
 *
 * Tab assume o general (depois do posicionamento) e volta ao modo tático.
 * Os batalhões selecionados ao assumir recebem as ordens do general; sem
 * seleção, o exército inteiro. Quando o general morre (ou o exército
 * debanda, ou a batalha acaba) o modo desliga sozinho e a batalha segue
 * normal, no modo tático, até o fim.
 *
 * Câmera: a cada quadro, Engine.SetCameraData põe a câmera na cabeça do
 * general, com guinada e arfagem do mouse. A posição é interpolada pelo
 * relógio da simulação (cada turno traz a hora exata). A altura dos olhos é
 * "view.height.min", que a campanha ajusta antes da batalha
 * (gui/common/tw_general_view_config.js): sem ela (partida avulsa) o modo
 * não aparece.
 *
 * Teclas: WASD andar, Shift correr, botão esquerdo atacar (alvo na mira ou
 * à frente), mouse/botão direito/setas olhar, 1 avançar até a mira, 2 carga,
 * 3 formar atrás do general, 4 parar, Q reunir, E inspirar, C primeira/
 * terceira pessoa, [ ] sensibilidade, F1 ajuda, Tab modo tático.
 */
var g_TWG = {
	"enabled": false,
	"active": false,
	"status": null,
	"keys": {},
	"mouse": { "x": 0, "y": 0, "left": false, "right": false, "dragX": 0, "dragY": 0, "lookX": 0, "lookY": 0, "seen": false, "moved": false },
	"yaw": 0,
	"pitch": 0.08,
	"view": "first",
	"sens": 1,
	"samples": [],
	"clock": null,
	"lastRt": 0,
	"lastFrame": 0,
	"tpCam": null,
	"tpY": null,
	"move": { "dx": 0, "dz": 0, "run": false, "sent": 0 },
	"lookSent": 0,
	"lookYaw": 0,
	"nextAttack": 0,
	"hidden": {},
	"hotkeys": null,
	"battalions": [],
	"intro": { "text": "", "until": 0 },
	"feed": [],
	"helpOpen": false,
	"cursor": "",
	"lastHp": 0,
	"damageUntil": 0,
	"notice": ""
};

var TWG_SYM = {
	"tab": 9, "shift": [1073742049, 1073742053], "ctrl": [1073742048, 1073742052], "alt": [1073742050, 1073742054]
};
var TWG_KEY = {
	"forward": [119], "back": [115], "left": [97], "right": [100],
	"run": [1073742049, 1073742053],
	"turnLeft": [1073741904], "turnRight": [1073741903], "lookUp": [1073741906], "lookDown": [1073741905],
	"advance": [49], "charge": [50], "rally": [51], "hold": [52],
	"abilityRally": [113], "abilityInspire": [101],
	"view": [99], "sensDown": [91], "sensUp": [93], "help": [1073741882], "toggle": [9]
};

/** Teclas de atalho do jogo que continuam valendo no modo. */
var TWG_HOTKEY_WHITELIST = ["session.gui.menu.toggle", "pause", "chat", "screenshot", "bigscreenshot", "togglefullscreen",
	"session.gui.toggle", "summary", "silhouettes", "session.savedgames.quicksave", "session.savedgames.quickload",
	"profile.toggle", "profile2.toggle", "console.toggle", "wireframe", "fps.toggle", "cancel", "confirm"];

/** Teclas da câmera tática que o motor lê a cada quadro: desligadas no modo (WASD andam). */
var TWG_CAMERA_HOTKEYS = ["hotkey.camera.up", "hotkey.camera.down", "hotkey.camera.left", "hotkey.camera.right",
	"hotkey.camera.rotate.up", "hotkey.camera.rotate.down", "hotkey.camera.rotate.cw", "hotkey.camera.rotate.ccw",
	"hotkey.camera.zoom.in", "hotkey.camera.zoom.out", "hotkey.camera.pan", "hotkey.camera.reset",
	"hotkey.camera.togglebirdseyeview", "hotkey.camera.lastattackfocus",
	"hotkey.camera.jump.1", "hotkey.camera.jump.2", "hotkey.camera.jump.3", "hotkey.camera.jump.4"];

/** Painéis do modo tático ocultos no modo (voltam ao sair). */
var TWG_HIDE = ["minimapPanel", "supplementalSelectionDetails", "selectionDetails", "unitCommands", "panelEntityPanel",
	"researchProgress", "twUnitCards", "twDeployPanel"];

var TWG_ORDER_TEXT = {
	"advance": "Forward! The army advances to the point you are looking at.",
	"charge": "Charge! Every battalion attacks the nearest enemy.",
	"rally": "To me! The army forms up behind the general.",
	"hold": "Halt! The army holds its ground."
};

function twgObj(name)
{
	return Engine.GetGUIObjectByName(name);
}

function twgSetSize(obj, l, t, r, b)
{
	if ([l, t, r, b].every(isFinite))
		obj.size = l + " " + t + " " + r + " " + b;
}

function twgCommand(type, data)
{
	Engine.PostNetworkCommand(Object.assign({ "type": type }, data || {}));
}

function twgHeld(name)
{
	return TWG_KEY[name].some(k => g_TWG.keys[k]);
}

function twgKeyIs(name, sym)
{
	return TWG_KEY[name].indexOf(sym) != -1;
}

function twgModifiers()
{
	return [...TWG_SYM.shift, ...TWG_SYM.ctrl, ...TWG_SYM.alt].some(k => g_TWG.keys[k]);
}

/** Menu, chat, pausa ou fim de partida: o mouse volta a ser do jogo. */
function twgUiOpen()
{
	return Engine.IsPaused() ||
		typeof g_Menu != "undefined" && g_Menu && g_Menu.isOpen ||
		typeof g_Chat != "undefined" && g_Chat && g_Chat.ChatWindow && g_Chat.ChatWindow.isOpen() ||
		false;
}

function twgCanAct()
{
	const s = g_TWG.status;
	return g_TWG.active && s && s.alive && !s.blocked && !twgUiOpen();
}

function twgScreen()
{
	const size = twgObj("twgHud").getComputedSize();
	const scale = +Engine.ConfigDB_GetValue("user", "gui.scale") || 1;
	return { "w": size.right * scale, "h": size.bottom * scale, "scale": scale };
}

function twgMessage(text, big)
{
	if (big)
		g_TWG.intro = { "text": text, "until": Date.now() + 4000 };
	g_TWG.feed.push({ "text": text, "until": Date.now() + 6000 });
	if (g_TWG.feed.length > 4)
		g_TWG.feed.shift();
}

// --------------------------------------------------------- ligar/desligar ----

/** Batalhões (líderes) na seleção do modo tático. */
function twgSelectedBattalions()
{
	const out = [];
	for (const ent of g_Selection.toList())
	{
		const state = GetEntityState(ent);
		if (state && state.battalion && state.battalion.leader == state.id && state.player == g_ViewedPlayer)
			out.push(ent);
	}
	return out;
}

function twgBlockedText(reason)
{
	return {
		"deploy": translate("Finish the deployment first (Start Battle), then take command of your general."),
		"dead": translate("Your general has fallen."),
		"flight": translate("Your army is routing: the general flees with it."),
		"finished": translate("The battle is over."),
		"nogeneral": translate("Your army has no general in this battle.")
	}[reason] || "";
}

function twgEnter()
{
	const s = g_TWG.status;
	if (!s || g_TWG.active)
		return;
	if (s.blocked)
	{
		g_TWG.notice = twgBlockedText(s.blocked);
		g_TWG.noticeUntil = Date.now() + 3500;
		return;
	}
	g_TWG.battalions = twgSelectedBattalions();
	twgCommand("tw-general-view", { "on": true, "battalions": g_TWG.battalions });
	g_TWG.active = true;
	g_TWG.enteredAt = Date.now();
	g_TWG.yaw = s.yaw || 0;
	g_TWG.pitch = 0.08;
	g_TWG.samples = [];
	g_TWG.clock = null;
	g_TWG.tpCam = null;
	g_TWG.tpY = null;
	g_TWG.move = { "dx": 0, "dz": 0, "run": false, "sent": 0 };
	g_TWG.lastHp = s.hp;
	g_TWG.mouse.left = g_TWG.mouse.right = false;
	g_TWG.mouse.seen = false; // o primeiro movimento não pode virar um salto da visão
	// Câmera tática de agora: volta assim ao sair.
	g_TWG.rtsCamera = { "rot": Engine.GetCameraRotation(), "zoom": Engine.GetCameraZoom() };
	twgSample(s);
	g_Selection.reset();

	// Painéis do modo tático.
	g_TWG.hidden = {};
	for (const name of TWG_HIDE)
	{
		const obj = Engine.TryGetGUIObjectByName(name);
		if (obj)
		{
			g_TWG.hidden[name] = obj.hidden;
			obj.hidden = true;
		}
	}
	// Teclas da câmera tática (o motor as lê a cada quadro).
	g_TWG.hotkeys = {};
	for (const key of TWG_CAMERA_HOTKEYS)
	{
		g_TWG.hotkeys[key] = Engine.ConfigDB_GetValue("user", key);
		Engine.ConfigDB_CreateValue("user", key, "");
	}
	Engine.ReloadHotkeys();

	twgObj("twgHud").hidden = false;
	twgObj("twgPrompt").hidden = true;
	twgObj("twgHelpText").caption = twgHelpText();
	twgMessage(g_TWG.battalions.length ?
		sprintf(translate("You lead %(name)s. %(count)s selected battalions follow your orders."), { "name": s.name, "count": g_TWG.battalions.length }) :
		sprintf(translate("You lead %(name)s. The whole army follows your orders."), { "name": s.name }), true);
}

/**
 * Volta ao modo tático. reason: "" (o jogador pediu), "dead", "flight", "finished".
 */
function twgLeave(reason)
{
	if (!g_TWG.active)
		return;
	g_TWG.active = false;
	if (!reason)
		twgCommand("tw-general-view", { "on": false });

	for (const name in g_TWG.hidden)
	{
		const obj = Engine.TryGetGUIObjectByName(name);
		if (obj)
			obj.hidden = g_TWG.hidden[name];
	}
	g_TWG.hidden = {};
	twgRestoreHotkeys();
	twgObj("twgHud").hidden = true;
	twgObj("twgHelp").hidden = true;
	g_TWG.helpOpen = false;
	g_TWG.cursor = "";
	Engine.ResetCursor();

	// Câmera tática sobre o lugar do general.
	const s = g_TWG.status;
	const last = g_TWG.samples[g_TWG.samples.length - 1];
	const x = last ? last.x : s && s.x, z = last ? last.z : s && s.z;
	if (isFinite(x) && isFinite(z))
	{
		// O "y" é a altura do ponto focado: a do general (com 0 a câmera ia para baixo do chão).
		const y = last ? last.y : s.y;
		const rts = g_TWG.rtsCamera;
		const rotX = rts && rts.rot && rts.rot.x > 0.2 ? rts.rot.x : (+Engine.ConfigDB_GetValue("user", "view.rotate.x.default") || 35) * Math.PI / 180;
		const zoom = rts && rts.zoom > 20 ? rts.zoom : +Engine.ConfigDB_GetValue("user", "view.zoom.default") || 120;
		Engine.SetCameraData(x, y, z, rotX, g_TWG.yaw, zoom);
	}
	// A seleção de antes volta (os que ainda vivem).
	const alive = g_TWG.battalions.filter(ent => GetEntityState(ent));
	if (alive.length)
		g_Selection.addList(alive);

	const text = reason == "dead" ? translate("Your general has fallen! The battle goes on: command your army from the tactical view.") :
		reason == "flight" ? translate("Your army is routing and the general flees with it. Back to the tactical view.") :
			reason == "finished" ? "" : "";
	if (text)
	{
		g_TWG.notice = text;
		g_TWG.noticeUntil = Date.now() + 7000;
	}
}

function twgRestoreHotkeys()
{
	if (!g_TWG.hotkeys)
		return;
	for (const key in g_TWG.hotkeys)
	{
		const old = g_TWG.hotkeys[key];
		if (old !== undefined && old !== Engine.ConfigDB_GetValue("default", key))
			Engine.ConfigDB_CreateValue("user", key, old);
		else
			Engine.ConfigDB_RemoveValue("user", key);
	}
	g_TWG.hotkeys = null;
	Engine.ReloadHotkeys();
}

// ------------------------------------------------------------- entrada ----

{
	const origBefore = handleInputBeforeGui;
	handleInputBeforeGui = function(ev, hoveredObject)
	{
		if (g_TWG.enabled && twgHandleBefore(ev))
			return true;
		return origBefore.apply(this, arguments);
	};
	const origAfter = handleInputAfterGui;
	handleInputAfterGui = function(ev)
	{
		if (g_TWG.active && twgHandleAfter(ev))
			return true;
		return origAfter.apply(this, arguments);
	};
	const origCursor = updateCursorAndTooltip;
	updateCursorAndTooltip = function()
	{
		if (g_TWG.active && !twgUiOpen())
			return;
		g_TWG.cursor = "";
		return origCursor.apply(this, arguments);
	};
	// Ao sair da partida, a câmera e as teclas voltam ao que o jogador tinha.
	const nextPage = getNextPageOpenRequest;
	getNextPageOpenRequest = function()
	{
		twgRestoreHotkeys();
		twGeneralViewRestoreConfig();
		Engine.ResetCursor();
		return nextPage.apply(this, arguments);
	};
}

function twgHandleBefore(ev)
{
	// Teclas: o estado é guardado sempre (modificadores do Tab).
	if (ev.type == "keydown" || ev.type == "keyup")
	{
		const sym = ev.keysym && ev.keysym.sym;
		if (sym === undefined)
			return false;
		const down = ev.type == "keydown";
		const was = !!g_TWG.keys[sym];
		g_TWG.keys[sym] = down;
		if (!g_TWG.active)
		{
			// Modo tático: só o Tab (sem Shift/Ctrl/Alt) interessa.
			if (sym == TWG_SYM.tab && down && !was && !twgModifiers() && !twgUiOpen() && g_TWG.status)
			{
				twgEnter();
				return true;
			}
			return false;
		}
		if (twgUiOpen())
			return false;
		if (down && !was)
			twgKeyPressed(sym);
		for (const name in TWG_KEY)
			if (twgKeyIs(name, sym))
				return true;
		return false;
	}
	if (!g_TWG.active)
		return false;

	if (ev.type == "mousemotion")
	{
		const m = g_TWG.mouse;
		if (m.seen)
		{
			const dx = ev.x - m.x, dy = ev.y - m.y;
			if (m.right)
			{
				m.dragX += dx;
				m.dragY += dy;
			}
			else
			{
				m.lookX += dx;
				m.lookY += dy;
			}
			if (dx || dy)
				m.moved = true;
		}
		m.x = ev.x;
		m.y = ev.y;
		m.seen = true;
		return false;
	}
	if (ev.type == "mousebuttonup")
	{
		if (ev.button == SDL_BUTTON_LEFT)
			g_TWG.mouse.left = false;
		if (ev.button == SDL_BUTTON_RIGHT)
			g_TWG.mouse.right = false;
		return false;
	}
	if (twgUiOpen())
		return false;
	if (ev.type == "hotkeydown" || ev.type == "hotkeyup" || ev.type == "hotkeypress")
	{
		if (ev.type == "hotkeydown" && (ev.hotkey == "camera.zoom.wheel.in" || ev.hotkey == "camera.zoom.wheel.out"))
			twgSetView(ev.hotkey == "camera.zoom.wheel.in" ? "first" : "third");
		return TWG_HOTKEY_WHITELIST.indexOf(ev.hotkey) == -1;
	}
	return false;
}

function twgHandleAfter(ev)
{
	if (ev.type == "mousebuttondown")
	{
		if (ev.button == SDL_BUTTON_LEFT)
		{
			g_TWG.mouse.left = true;
			g_TWG.nextAttack = 0;
		}
		else if (ev.button == SDL_BUTTON_RIGHT)
		{
			g_TWG.mouse.right = true;
			g_TWG.mouse.dragX = 0;
			g_TWG.mouse.dragY = 0;
		}
		return true;
	}
	return ev.type == "mousebuttonup";
}

function twgSetView(view)
{
	g_TWG.view = view;
	g_TWG.tpCam = null;
}

function twgKeyPressed(sym)
{
	if (twgKeyIs("toggle", sym))
	{
		twgLeave("");
		return;
	}
	if (twgKeyIs("help", sym))
	{
		g_TWG.helpOpen = !g_TWG.helpOpen;
		twgObj("twgHelp").hidden = !g_TWG.helpOpen;
		return;
	}
	if (twgKeyIs("view", sym))
	{
		twgSetView(g_TWG.view == "first" ? "third" : "first");
		return;
	}
	if (twgKeyIs("sensDown", sym) || twgKeyIs("sensUp", sym))
	{
		g_TWG.sens = Math.max(0.2, Math.min(4, g_TWG.sens * (twgKeyIs("sensUp", sym) ? 1.15 : 1 / 1.15)));
		Engine.ConfigDB_CreateValue("user", "twgeneral.sensitivity", String(+g_TWG.sens.toFixed(2)));
		twgMessage(sprintf(translate("Mouse sensitivity: %(value)s"), { "value": g_TWG.sens.toFixed(2) }));
		return;
	}
	if (!twgCanAct())
		return;
	for (const mode of ["advance", "charge", "rally", "hold"])
		if (twgKeyIs(mode, sym))
		{
			twgOrder(mode);
			return;
		}
	if (twgKeyIs("abilityRally", sym) || twgKeyIs("abilityInspire", sym))
	{
		const ability = twgKeyIs("abilityRally", sym) ? "rally" : "inspire";
		const cooldown = g_TWG.status.abilities && g_TWG.status.abilities[ability];
		if (cooldown > 0)
		{
			twgMessage(sprintf(translate("Not ready yet (%(seconds)s s)."), { "seconds": cooldown }));
			return;
		}
		twgCommand("battalion-ability", { "entities": [g_TWG.status.ent], "ability": ability });
		twgMessage(ability == "rally" ? translate("Rally! Nearby battalions regain their courage.") :
			translate("The general inspires the battalions around him!"), true);
	}
}

function twgOrder(mode)
{
	const data = { "mode": mode };
	if (mode == "advance")
	{
		const scr = twgScreen();
		const p = Engine.GetTerrainAtScreenPoint(scr.w / 2, scr.h / 2);
		const s = g_TWG.status;
		// Mira no céu: avança 120 m na direção do olhar.
		if (p && isFinite(p.x) && Math.hypot(p.x - s.x, p.z - s.z) < 600 && g_TWG.pitch > -0.02)
		{
			data.x = p.x;
			data.z = p.z;
		}
		else
		{
			data.x = s.x + Math.sin(g_TWG.yaw) * 120;
			data.z = s.z + Math.cos(g_TWG.yaw) * 120;
		}
	}
	twgCommand("tw-general-order", data);
	twgMessage(translate(TWG_ORDER_TEXT[mode]), true);
	Engine.GuiInterfaceCall("PlaySound", { "name": mode == "hold" ? "order_stop" : mode == "rally" ? "order_walk" : "order_attack", "entity": g_TWG.status.ent });
}

// ---------------------------------------------------------- simulação ----

function twgSample(status)
{
	const S = g_TWG.samples;
	const t = status.simTime;
	const last = S[S.length - 1];
	if (last && t <= last.t)
	{
		if (t == last.t)
			return;
		S.length = 0; // jogo carregado: recomeça
	}
	S.push({ "x": status.x, "y": status.y, "z": status.z, "t": t, "arrived": Date.now(), "alive": status.alive });
	if (S.length > 12)
		S.shift();
}

/**
 * Posição do general neste quadro: um relógio local acompanha a hora da
 * simulação e a imagem mostra a simulação um turno atrás, sempre entre dois
 * turnos conhecidos (a chegada dos turnos é irregular e fazia tremer).
 */
function twgInterpolatedPos(now, dt)
{
	const S = g_TWG.samples;
	if (!S.length)
		return null;
	const b = S[S.length - 1];
	if (S.length < 2 || !b.alive)
		return b;
	const rate = Engine.IsPaused() ? 0 : Engine.GetSimRate();
	const target = b.t + (now - b.arrived) * rate;
	if (g_TWG.clock === null || Math.abs(target - g_TWG.clock) > 500)
		g_TWG.clock = target;
	else
		g_TWG.clock += dt * 1000 * rate + (target - g_TWG.clock) * Math.min(1, dt * 4);
	const interval = Math.max(50, Math.min(500, b.t - S[S.length - 2].t));
	let rt = g_TWG.clock - interval - 40;
	if (rt < g_TWG.lastRt && g_TWG.lastRt - rt < 300)
		rt = g_TWG.lastRt;
	g_TWG.lastRt = rt;

	const lerp = (a, c, k) => ({ "x": a.x + (c.x - a.x) * k, "y": a.y + (c.y - a.y) * k, "z": a.z + (c.z - a.z) * k });
	const jump = (a, c) => !a.alive || Math.hypot(c.x - a.x, c.z - a.z) > 12;
	if (rt >= b.t)
	{
		const a = S[S.length - 2];
		return jump(a, b) ? b : lerp(b, { "x": 2 * b.x - a.x, "y": 2 * b.y - a.y, "z": 2 * b.z - a.z }, Math.min(rt - b.t, 120) / (b.t - a.t));
	}
	for (let i = S.length - 1; i > 0; --i)
	{
		const a = S[i - 1], c = S[i];
		if (a.t <= rt)
			return jump(a, c) ? c : lerp(a, c, (rt - a.t) / (c.t - a.t));
	}
	return S[0];
}

function twgSteer(dt)
{
	let dyaw = 0, dpitch = 0;
	if (twgHeld("turnLeft")) dyaw -= 1.9 * dt;
	if (twgHeld("turnRight")) dyaw += 1.9 * dt;
	if (twgHeld("lookUp")) dpitch -= 1.2 * dt;
	if (twgHeld("lookDown")) dpitch += 1.2 * dt;
	const m = g_TWG.mouse;
	if (!twgUiOpen() && m.seen)
	{
		const scr = twgScreen();
		const nx = (m.x - scr.w / 2) / (scr.w / 2);
		const ny = (m.y - scr.h / 2) / (scr.h / 2);
		dyaw += m.dragX * 0.0042 * g_TWG.sens + m.lookX * 0.0026 * g_TWG.sens;
		dpitch += m.dragY * 0.0042 * g_TWG.sens + m.lookY * 0.0026 * g_TWG.sens;
		// O cursor (oculto) preso na borda continua girando: o motor não o recentraliza.
		if (m.moved && !m.right)
		{
			const edge = v => {
				const a = Math.abs(v);
				return a < 0.96 ? 0 : Math.sign(v) * Math.min(1, (a - 0.96) / 0.035);
			};
			dyaw += edge(nx) * 2.4 * g_TWG.sens * dt;
			dpitch += edge(ny) * 1.3 * g_TWG.sens * dt;
		}
	}
	m.dragX = m.dragY = m.lookX = m.lookY = 0;
	g_TWG.yaw += dyaw;
	if (g_TWG.yaw > Math.PI) g_TWG.yaw -= 2 * Math.PI;
	if (g_TWG.yaw < -Math.PI) g_TWG.yaw += 2 * Math.PI;
	g_TWG.pitch = Math.max(-0.9, Math.min(1.2, g_TWG.pitch + dpitch));
}

function twgCamera(now, dt)
{
	const s = g_TWG.status;
	const pos = twgInterpolatedPos(now, dt);
	if (!pos || !s)
		return null;
	const eye = +Engine.ConfigDB_GetValue("user", "view.height.min") || 2;
	const yaw = g_TWG.yaw;
	const pitch = g_TWG.pitch;
	let cam;
	if (g_TWG.view == "third")
	{
		// Atrás do general (mais longe a cavalo); a posição segue com suavidade.
		const back = s.cavalry ? 10 : 7, side = s.cavalry ? 0 : 1.2;
		const p = Math.max(0.12, pitch + 0.22);
		const want = {
			"x": pos.x - Math.sin(yaw) * back * Math.cos(p) + Math.cos(yaw) * side,
			"z": pos.z - Math.cos(yaw) * back * Math.cos(p) - Math.sin(yaw) * side
		};
		const c = g_TWG.tpCam;
		if (!c || Math.hypot(want.x - c.x, want.z - c.z) > 20)
			g_TWG.tpCam = want;
		else
		{
			const k = 1 - Math.exp(-dt * 14);
			c.x += (want.x - c.x) * k;
			c.z += (want.z - c.z) * k;
		}
		const height = eye + back * Math.sin(p);
		cam = { "x": g_TWG.tpCam.x, "z": g_TWG.tpCam.z, "pitch": p, "yaw": yaw, "zoom": 0.4 + height / Math.sin(p) };
	}
	else
	{
		// Um pouco à frente do rosto (a cavalo, sobre o pescoço do cavalo).
		const bob = g_TWG.move.dx || g_TWG.move.dz ? Math.sin(now / (g_TWG.move.run ? 85 : 140)) * 0.005 : 0;
		const fwd = s.cavalry ? 3.4 : 0.6;
		cam = { "x": pos.x + Math.sin(yaw) * fwd, "z": pos.z + Math.cos(yaw) * fwd, "pitch": pitch + bob, "yaw": yaw, "zoom": 0.1 };
		g_TWG.tpCam = null;
	}
	Engine.SetCameraData(cam.x, pos.y + eye, cam.z, cam.pitch, cam.yaw, cam.zoom);
	let real = Engine.GetCameraPosition();
	if (g_TWG.tpCam)
	{
		// 3ª pessoa: a altura que o motor dá acompanha cada morro sob a câmera; suaviza.
		const y0 = real.y;
		if (g_TWG.tpY === null || Math.abs(y0 - g_TWG.tpY) > 15)
			g_TWG.tpY = y0;
		else
			g_TWG.tpY += (y0 - g_TWG.tpY) * (1 - Math.exp(-dt * 3));
		const zoom = Math.max(0.5, cam.zoom + (g_TWG.tpY - y0) / Math.sin(cam.pitch));
		Engine.SetCameraData(cam.x, pos.y + eye, cam.z, cam.pitch, cam.yaw, zoom);
		real = Engine.GetCameraPosition();
	}
	else
		g_TWG.tpY = null;
	cam.x = real.x;
	cam.y = real.y;
	cam.z = real.z;
	return cam;
}

/** Projeta um ponto do mundo na tela (unidades da interface). */
function twgProject(cam, x, y, z, scr)
{
	const sy = Math.sin(cam.yaw), cy = Math.cos(cam.yaw);
	const sp = Math.sin(cam.pitch), cp = Math.cos(cam.pitch);
	const f = [sy * cp, -sp, cy * cp];
	const r = [cy, 0, -sy];
	const u = [f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0]];
	const v = [x - cam.x, y - cam.y, z - cam.z];
	const dz = v[0] * f[0] + v[1] * f[1] + v[2] * f[2];
	if (dz < 0.5)
		return null;
	const dx = v[0] * r[0] + v[1] * r[1] + v[2] * r[2];
	const dy = v[0] * u[0] + v[1] * u[1] + v[2] * u[2];
	const fov = (+Engine.ConfigDB_GetValue("user", "view.fov") || 45) * Math.PI / 180;
	const t = Math.sin(fov / 2) / Math.cos(fov / 2);
	const aspect = scr.w / scr.h;
	return {
		"x": (scr.w / 2 + dx / dz / (t * aspect) * scr.w / 2) / scr.scale,
		"y": (scr.h / 2 - dy / dz / t * scr.h / 2) / scr.scale,
		"dist": dz
	};
}

function twgUpdateMove(now)
{
	const can = twgCanAct();
	const f = can ? (twgHeld("forward") ? 1 : 0) - (twgHeld("back") ? 1 : 0) : 0;
	const r = can ? (twgHeld("right") ? 1 : 0) - (twgHeld("left") ? 1 : 0) : 0;
	const yaw = g_TWG.yaw;
	let dx = Math.sin(yaw) * f + Math.cos(yaw) * r;
	let dz = Math.cos(yaw) * f - Math.sin(yaw) * r;
	const len = Math.hypot(dx, dz);
	if (len > 0)
	{
		dx /= len;
		dz /= len;
	}
	const run = can && twgHeld("run") && f > 0;
	const m = g_TWG.move;
	const moving = len > 0;
	const wasMoving = m.dx || m.dz;
	const turned = moving && wasMoving && dx * m.dx + dz * m.dz < 0.985;
	// No máximo uma correção de rumo por turno (senão o general recalcula o caminho e para).
	if (moving != wasMoving || run != m.run || turned && now - m.sent > 220 || moving && now - m.sent > 450)
	{
		twgCommand("tw-general-move", { "dx": dx, "dz": dz, "run": run, "yaw": yaw });
		g_TWG.move = { "dx": moving ? dx : 0, "dz": moving ? dz : 0, "run": run, "sent": now };
	}
	else if (!moving && can && Math.abs(yaw - g_TWG.lookYaw) > 0.12 && now - g_TWG.lookSent > 250)
	{
		twgCommand("tw-general-look", { "yaw": yaw });
		g_TWG.lookYaw = yaw;
		g_TWG.lookSent = now;
	}
}

/** Inimigo sob a mira (com uma pequena ajuda em volta do centro). */
function twgAimTarget()
{
	const scr = twgScreen();
	const x = scr.w / 2, y = scr.h / 2;
	const owner = ent => GetEntityState(ent)?.player;
	const enemy = ent => {
		const p = owner(ent);
		return p > 0 && p != g_ViewedPlayer && g_Players[g_ViewedPlayer] && g_Players[g_ViewedPlayer].isEnemy[p];
	};
	const ent = Engine.PickEntityAtPoint(x, y);
	if (ent && ent != INVALID_ENTITY && enemy(ent))
		return ent;
	const r = 40;
	for (let p = 1; p < g_Players.length; ++p)
	{
		if (p == g_ViewedPlayer || !g_Players[g_ViewedPlayer].isEnemy[p])
			continue;
		const near = Engine.PickPlayerEntitiesInRect(x - r, y - r, x + r, y + r, p);
		if (near && near.length)
			return near[0];
	}
	return INVALID_ENTITY;
}

// ---------------------------------------------------------------- quadro ----

function twgTick()
{
	if (!g_TWG.enabled)
		return;
	const now = Date.now();
	const dt = Math.min(0.1, g_TWG.lastFrame ? (now - g_TWG.lastFrame) / 1000 : 0);
	g_TWG.lastFrame = now;
	if (g_TWG.autotest)
		twgAutotest(now);
	if (!g_TWG.active)
	{
		twgUpdatePrompt(now);
		return;
	}
	if (g_Selection.size())
		g_Selection.reset();
	for (const name of TWG_HIDE)
	{
		const obj = Engine.TryGetGUIObjectByName(name);
		if (obj && !obj.hidden)
		{
			if (!(name in g_TWG.hidden))
				g_TWG.hidden[name] = false;
			obj.hidden = true;
		}
	}
	if (!Engine.IsPaused())
		twgSteer(dt);
	const cam = twgCamera(now, dt);
	twgUpdateMove(now);
	if (twgCanAct() && g_TWG.mouse.left && now >= g_TWG.nextAttack)
	{
		g_TWG.nextAttack = now + 400;
		twgCommand("tw-general-attack", { "target": twgAimTarget(), "yaw": g_TWG.yaw });
	}
	// Mira: muda de cor sobre inimigos e aliados; o cursor do sistema fica oculto.
	if (!twgUiOpen())
	{
		const scr = twgScreen();
		const ent = Engine.PickEntityAtPoint(scr.w / 2, scr.h / 2);
		const owner = ent && ent != INVALID_ENTITY && ent != g_TWG.status.ent ? GetEntityState(ent)?.player : undefined;
		const kind = owner === undefined || owner <= 0 ? "" : owner == g_ViewedPlayer ? "_ally" : g_Players[g_ViewedPlayer].isEnemy[owner] ? "_enemy" : "";
		twgObj("twgCrosshair").sprite = "stretched:session/tw_general/crosshair" + kind + ".png";
		if (g_TWG.cursor != "action-blank")
		{
			Engine.SetCursor("action-blank");
			g_TWG.cursor = "action-blank";
		}
	}
	twgUpdateHud(now, cam);
}

/** Aviso no modo tático (Tab assume o general) e mensagens depois de sair. */
function twgUpdatePrompt(now)
{
	const prompt = twgObj("twgPrompt");
	const s = g_TWG.status;
	let text = "";
	if (g_TWG.notice && now < g_TWG.noticeUntil)
		text = g_TWG.notice;
	else if (s && s.alive && !s.blocked)
		text = translate("Tab: take command of your general in first person");
	prompt.hidden = !text;
	if (text)
	{
		twgObj("twgPromptText").caption = text;
		prompt.size = text.length > 70 ? "50%-330 100 50%+330 124" : "50%-210 100 50%+210 124";
	}
}

function twgUpdate()
{
	if (!g_TWG.enabled)
	{
		// A simulação só começa depois de carregar a interface: tenta algumas vezes.
		if ((g_TWG.tries = (g_TWG.tries || 0) + 1) <= 50)
			twgInit();
		return;
	}
	if (g_IsObserver)
		return;
	const status = Engine.GuiInterfaceCall("TWGetGeneralStatus", g_ViewedPlayer);
	if (!status)
		return;
	const old = g_TWG.status;
	g_TWG.status = status;
	if (!g_TWG.active)
		return;
	twgSample(status);
	if (old && status.hp < old.hp)
		g_TWG.damageUntil = Date.now() + 450;
	// O general caiu, o exército debandou ou a batalha acabou: volta ao modo tático.
	if (!status.alive)
		twgLeave("dead");
	else if (status.blocked)
		twgLeave(status.blocked);
	else if (!status.active && Date.now() - g_TWG.enteredAt > 2000)
		twgLeave("dead");
}

function twgInit()
{
	// Só na batalha da campanha (a câmera foi preparada antes de lançar).
	if (!Engine.ConfigDB_GetValue("user", TW_GENERAL_VIEW_CONFIG_KEY) || g_IsObserver)
		return;
	g_TWG.enabled = true;
	g_TWG.sens = +(Engine.ConfigDB_GetValue("user", "twgeneral.sensitivity") || 1) || 1;
	g_TWG.autotest = Engine.ConfigDB_GetValue("user", "twgeneral.autotest") == "true";
	g_TWG.autotestStart = Date.now();
	twgUpdate();
}

// ----------------------------------------------------------------- HUD ----

function twgUpdateHud(now, cam)
{
	const s = g_TWG.status;
	if (!s)
		return;
	const scr = twgScreen();
	twgObj("twgName").caption = s.name;
	const hpFrac = s.maxHp ? Math.max(0, s.hp / s.maxHp) : 0;
	twgObj("twgHealthBar").size = "0 0 " + Math.round(hpFrac * 100) + "% 100%";
	twgObj("twgHealthText").caption = Math.ceil(s.hp) + " / " + Math.ceil(s.maxHp);
	twgObj("twgState").caption = (s.fighting ? translate("Fighting") : g_TWG.move.dx || g_TWG.move.dz ? g_TWG.move.run ? translate("Running") : translate("Marching") : translate("Standing")) +
		"   ·   " + (g_TWG.view == "first" ? translate("First person") : translate("Third person"));
	const ab = s.abilities || {};
	const abText = (key, name, cd) => key + " " + name + (cd > 0 ? " (" + cd + " s)" : " — " + translate("ready"));
	twgObj("twgAbilities").caption = abText("Q", translate("Rally"), ab.rally) + "     " + abText("E", translate("Inspire"), ab.inspire);
	twgObj("twgVignette").hidden = !(now < g_TWG.damageUntil || hpFrac < 0.3);

	// Exército: batalhões, em fuga, sob as ordens do general.
	const allies = s.markers.filter(m => m.kind == "ally");
	const routing = allies.filter(m => m.routing).length;
	const soldiers = allies.reduce((sum, m) => sum + m.strength, 0);
	twgObj("twgArmy").caption = sprintf(translate("Army: %(battalions)s battalions, %(soldiers)s soldiers"), { "battalions": allies.length, "soldiers": soldiers }) +
		(routing ? "\n" + sprintf(translate("%(count)s routing"), { "count": routing }) : "") +
		"\n" + (s.ordered ? sprintf(translate("Your orders: %(count)s selected battalions"), { "count": allies.filter(m => m.ordered).length }) : translate("Your orders: the whole army"));

	// Marcadores sobre os batalhões.
	let n = 0;
	if (cam)
		for (const m of s.markers)
		{
			if (n >= 40)
				break;
			const p = twgProject(cam, m.x, m.y + (m.kind == "enemyGeneral" ? 4 : 6), m.z, scr);
			if (!p || p.dist > 450 || p.x < -50 || p.y < -50 || p.x > scr.w / scr.scale + 50 || p.y > scr.h / scr.scale + 50)
				continue;
			const obj = twgObj("twgMarker[" + n + "]");
			obj.hidden = false;
			twgSetSize(obj, p.x - 90, p.y - 16, p.x + 90, p.y + 16);
			const icon = m.kind == "enemyGeneral" ? "enemy" : m.routing ? "rout" : m.ordered ? "order" : "ally";
			twgObj("twgMarkerIcon[" + n + "]").sprite = "stretched:session/tw_general/marker_" + icon + ".png";
			const text = twgObj("twgMarkerText[" + n + "]");
			text.caption = p.dist < 160 ? m.kind == "enemyGeneral" ? translate("Enemy general") : m.name + " (" + m.strength + ")" : "";
			text.textcolor = m.kind == "enemyGeneral" ? "255 120 100" : m.routing ? "240 170 90" : "220 235 210";
			++n;
		}
	for (; n < 40; ++n)
		twgObj("twgMarker[" + n + "]").hidden = true;

	const intro = twgObj("twgIntro");
	intro.caption = now < g_TWG.intro.until ? g_TWG.intro.text : "";
	g_TWG.feed = g_TWG.feed.filter(f => f.until > now);
	twgObj("twgFeed").caption = g_TWG.feed.filter(f => f.text != intro.caption).map(f => f.text).join("\n");
	twgObj("twgKeys").caption = translate("WASD move · Shift run · Click attack · 1 Advance · 2 Charge · 3 Form on me · 4 Halt · Q Rally · E Inspire · C Camera · F1 Help · Tab Tactical view");
}

function twgHelpText()
{
	return translate("Command your general") + "\n\n" +
		translate("W A S D — walk (Shift: run)") + "\n" +
		translate("Mouse — look around (right button dragged, arrow keys too)") + "\n" +
		translate("Left click — attack the enemy in the crosshair or in front of you") + "\n" +
		translate("Mouse wheel or C — first or third person") + "\n\n" +
		translate("Orders to your army (the battalions selected when you took command, or the whole army):") + "\n" +
		translate("1 — advance to the point in the crosshair, fighting on the way") + "\n" +
		translate("2 — charge: each battalion attacks the nearest enemy") + "\n" +
		translate("3 — form up in line behind the general") + "\n" +
		translate("4 — halt") + "\n" +
		translate("Q — rally routing battalions nearby · E — inspire the battalions nearby") + "\n\n" +
		translate("Tab — back to the tactical view (and back to the general)") + "\n" +
		escapeText(translate("[ ] — mouse sensitivity · F1 — close this help")) + "\n\n" +
		translate("If your general falls, the battle goes on in the tactical view.");
}

/**
 * Teste automático (configuração twgeneral.autotest=true): assume o general,
 * anda, gira, ataca, dá ordens e volta ao modo tático.
 */
function twgAutotest(now)
{
	const t = (now - g_TWG.autotestStart) / 1000;
	const once = (at, fn) => {
		if (t >= at && !g_TWG["auto" + at])
		{
			g_TWG["auto" + at] = true;
			fn();
		}
	};
	// Depois de sair: assume de novo e o general morre (apagado): volta sozinho ao modo tático.
	once(25, () => { twgEnter(); warn("TWGTEST reenter active=" + g_TWG.active); });
	once(27, () => Engine.PostNetworkCommand({ "type": "delete-entities", "entities": [g_TWG.status.ent] }));
	once(30, () => warn("TWGTEST after death active=" + g_TWG.active + " alive=" + g_TWG.status.alive + " notice=" + g_TWG.notice +
		" battle=" + uneval(Engine.GuiInterfaceCall("TWGetBattleStatus", g_ViewedPlayer)?.finished) + " hk=" + Engine.ConfigDB_GetValue("user", "hotkey.camera.up") +
		" hudHidden=" + twgObj("twgHud").hidden + " minimap=" + Engine.GetGUIObjectByName("minimapPanel").hidden));
	once(3, () => { if (typeof TWUpdateDeploy == "function") Engine.PostNetworkCommand({ "type": "tw-start-battle" }); });
	for (const at of [7, 8, 9, 10])
		once(at, () => { if (!g_TWG.active && !g_TWG.autoLeft) twgEnter(); });
	once(6, () => { g_TWG.keys[9] = false; twgEnter(); warn("TWGTEST enter active=" + g_TWG.active + " blocked=" + (g_TWG.status && g_TWG.status.blocked) + " at " + uneval(g_TWG.status && [g_TWG.status.x, g_TWG.status.z, g_TWG.status.cavalry, g_TWG.status.name])); });
	if (!g_TWG.active)
		return;
	const scr = twgScreen();
	if (!g_TWG.mouse.seen)
	{
		g_TWG.mouse.seen = true;
		g_TWG.mouse.x = scr.w / 2;
		g_TWG.mouse.y = scr.h / 2;
	}
	g_TWG.keys[119] = t > 7 && t < 16;
	g_TWG.keys[1073742049] = t > 10 && t < 14;
	if (t > 16 && t < 18)
		g_TWG.mouse.lookX += 6;
	g_TWG.mouse.left = t > 18 && t < 22;
	once(9, () => twgKeyPressed(49));
	once(12, () => twgKeyPressed(51));
	once(14, () => twgKeyPressed(113));
	once(15, () => twgKeyPressed(99));
	once(19, () => twgKeyPressed(99));
	once(12, () => warn("TWGTEST running " + uneval({ "run": g_TWG.move.run })));
	once(17, () => warn("TWGTEST third " + uneval({ "y": g_TWG.status.y, "cam": Engine.GetCameraPosition(), "zoom": Engine.GetCameraZoom(), "view": g_TWG.view, "tpl": g_TWG.status.template })));
	once(21, () => warn("TWGTEST first " + uneval({ "y": g_TWG.status.y, "cam": Engine.GetCameraPosition(), "view": g_TWG.view })));
	once(20, () => warn("TWGTEST status " + uneval({ "x": g_TWG.status.x, "z": g_TWG.status.z, "hp": g_TWG.status.hp, "fighting": g_TWG.status.fighting, "cam": Engine.GetCameraPosition(), "rot": Engine.GetCameraRotation() })));
	once(23, () => { g_TWG.autoLeft = true; twgLeave(""); });
	once(24, () => warn("TWGTEST left active=" + g_TWG.active + " cam=" + uneval(Engine.GetCameraPosition()) + " hk=" + Engine.ConfigDB_GetValue("user", "hotkey.camera.up")));
}

registerSimulationUpdateHandler(twgUpdate);
