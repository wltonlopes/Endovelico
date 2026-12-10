/**
 * Compatibilidade de gatilhos (Trigger) com o 0 A.D. 0.29+.
 *
 * O 0.29 trocou a API: RegisterTrigger(event, callback, enable, eventInfo, name),
 * DoAfterDelay(delay, callback) e DoRepeatedly(interval, callback, delay), onde
 * callback é um TriggerCallback. Os scripts do mod (maps/scripts/*.js) usam a
 * forma antiga, com o nome da ação em texto:
 *   RegisterTrigger(event, name, { enabled, action, interval, delay, entities... }, customData)
 *   DoAfterDelay(time, action, eventData)
 *   DoRepeatedly(time, action, eventData, start)
 * Sem isto os gatilhos nunca disparavam (aviso "callback isn't an instance of
 * TriggerCallback") e o modo FPS, as condições de vitória etc. não começavam.
 *
 * Aqui a forma antiga é traduzida para a nova e a ação recebe os mesmos
 * argumentos de antes: (eventData, customData, triggerData). Em versões sem
 * TriggerCallback nada muda.
 */
if (typeof TriggerCallback != "undefined" && !Trigger.prototype.LegacyTriggerAction)
{
	/** Chamada pelo Trigger.InvokeCallback com os argumentos guardados no callback. */
	Trigger.prototype.LegacyTriggerAction = function(args, eventData, eventInfo)
	{
		const action = this[args.action];
		if (!action)
		{
			warn(`Trigger: ação antiga '${args.action}' não existe.`);
			return;
		}
		if (args.timer)
			action.call(this, args.eventData);
		else
			action.call(this, eventData, args.customData, eventInfo);
	};

	const registerTrigger = Trigger.prototype.RegisterTrigger;
	Trigger.prototype.RegisterTrigger = function(event, callback, enable, eventInfo, name)
	{
		if (typeof callback != "string")
			return registerTrigger.apply(this, arguments);
		// Forma antiga: (event, name, triggerData, customData).
		const triggerName = callback;
		const triggerData = enable || {};
		const customData = eventInfo;
		const info = clone(triggerData);
		delete info.enabled;
		delete info.action;
		return registerTrigger.call(this, event,
			new TriggerCallback("LegacyTriggerAction", { "action": triggerData.action || triggerName, "customData": customData }),
			!!triggerData.enabled, info, triggerName);
	};

	const doAfterDelay = Trigger.prototype.DoAfterDelay;
	Trigger.prototype.DoAfterDelay = function(delay, callback, eventData)
	{
		if (typeof callback != "string")
			return doAfterDelay.apply(this, arguments);
		return doAfterDelay.call(this, delay,
			new TriggerCallback("LegacyTriggerAction", { "action": callback, "eventData": eventData, "timer": true }));
	};

	const doRepeatedly = Trigger.prototype.DoRepeatedly;
	Trigger.prototype.DoRepeatedly = function(interval, callback, eventData, start)
	{
		if (typeof callback != "string")
			return doRepeatedly.apply(this, arguments);
		return doRepeatedly.call(this, interval,
			new TriggerCallback("LegacyTriggerAction", { "action": callback, "eventData": eventData, "timer": true }), start);
	};
}
