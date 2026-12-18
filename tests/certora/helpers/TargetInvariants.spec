/*
 * What always holds for the distribution targets of ProtocolShareReserve. Checked in ReserveTargets.spec, and used by
 * the release specs through `requireInvariant`.
 */

methods {
    function maxLoopsLimit() external returns (uint256) envfree;
    function totalDistributions() external returns (uint256) envfree;
    function percentageSum(ProtocolShareReserve.Schema) external returns (uint256) envfree;
    function targetCount(ProtocolShareReserve.Schema, address) external returns (uint256) envfree;
}

/// The percentages of one schema add up to 0 or to 100% (ProtocolShareReserve.sol, `_ensurePercentages`)
invariant percentagesAddUp(ProtocolShareReserve.Schema schema)
    percentageSum(schema) == 0 || percentageSum(schema) == 10000;

/// No schema and destination pair is listed twice
invariant targetsAreUnique(ProtocolShareReserve.Schema schema, address destination)
    targetCount(schema, destination) <= 1;

/// Address 0 is never a target
invariant targetsAreNonzero(ProtocolShareReserve.Schema schema)
    targetCount(schema, 0) == 0;

/// The number of targets stays within the loop limit
invariant targetsWithinLimit()
    totalDistributions() <= maxLoopsLimit();
