/**
 * Câmera da batalha de campo da campanha com o general em primeira pessoa
 * (gui/session/tw_general_view.js).
 *
 * O motor só lê a configuração "view.*" quando a partida começa (trocar no
 * meio não muda nada). Por isso a campanha aplica estes valores antes de
 * lançar a batalha (game/Battle.js), só na memória (não vão para o arquivo
 * do jogador), e eles voltam ao sair da partida. Os valores deixam a câmera
 * descer à altura dos olhos e olhar para o horizonte, sem atrapalhar a
 * câmera tática (rolagem, zoom e rotação continuam como antes).
 *
 * "view.height.min" é a altura dos olhos: o motor põe a câmera nessa altura
 * sobre o chão (general a cavalo fica mais alto).
 */
var TW_GENERAL_VIEW_CONFIG_KEY = "twgeneral.savedconfig";
var TW_GENERAL_VIEW_EYE = { "infantry": 2.5, "cavalry": 4.3 };

function twGeneralViewCameraConfig(eyeHeight)
{
	return {
		"view.height.min": String(eyeHeight),
		"view.zoom.min": "0.1",
		"view.rotate.x.min": "-55",
		"view.rotate.x.max": "80",
		"view.near": "0.4",
		"view.fov": "55"
	};
}

/** Aplica a configuração (antes de lançar a batalha) e guarda os valores de antes. */
function twGeneralViewApplyConfig(eyeHeight)
{
	twGeneralViewRestoreConfig();
	const values = twGeneralViewCameraConfig(eyeHeight);
	const saved = {};
	for (const key in values)
	{
		saved[key] = Engine.ConfigDB_GetValue("user", key);
		Engine.ConfigDB_CreateValue("user", key, values[key]);
	}
	Engine.ConfigDB_CreateValue("user", TW_GENERAL_VIEW_CONFIG_KEY, JSON.stringify(saved));
}

/** Devolve os valores que o jogador tinha (ao sair da partida, ou se sobraram). */
function twGeneralViewRestoreConfig()
{
	const raw = Engine.ConfigDB_GetValue("user", TW_GENERAL_VIEW_CONFIG_KEY);
	if (!raw)
		return;
	let saved = {};
	try
	{
		saved = JSON.parse(raw);
	}
	catch (e)
	{
		saved = {};
	}
	for (const key in twGeneralViewCameraConfig(2))
	{
		if (saved[key] !== undefined && saved[key] !== "" && saved[key] !== Engine.ConfigDB_GetValue("default", key))
			Engine.ConfigDB_CreateValue("user", key, saved[key]);
		else
			Engine.ConfigDB_RemoveValue("user", key);
	}
	Engine.ConfigDB_RemoveValue("user", TW_GENERAL_VIEW_CONFIG_KEY);
}

/** Altura dos olhos do general de um template (a cavalo ou a pé). */
function twGeneralViewEye(template)
{
	let classes = "";
	try
	{
		const data = template && Engine.GetTemplate(template);
		classes = (data?.Identity?.Classes?._string || "") + " " + (data?.Identity?.VisibleClasses?._string || "");
	}
	catch (e)
	{
		classes = "";
	}
	return /\bCavalry\b/.test(classes) || /cav/.test(template || "") ? TW_GENERAL_VIEW_EYE.cavalry : TW_GENERAL_VIEW_EYE.infantry;
}
