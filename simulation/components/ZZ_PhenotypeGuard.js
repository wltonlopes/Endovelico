/**
 * Structures have no Phenotype. When a unit becomes a structure (a wagon that unpacks), ChangeEntityTemplate
 * passes the phenotype of the unit on, and Identity fails on the missing element: no phenotypes are possible then.
 */
{
	const phenotypeGuardBase = Identity.prototype.GetPossiblePhenotypes;
	Identity.prototype.GetPossiblePhenotypes = function()
	{
		return this.template.Phenotype ? phenotypeGuardBase.call(this) : [];
	};
}
