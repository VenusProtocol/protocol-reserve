import "../helpers/Rounding.spec";
import "../helpers/TargetInvariants.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve: how an amount is split by percentages.
 *
 * `getUnreleasedFunds` uses the same formula as `_releaseFund`, and ReserveRelease.spec checks that a release pays
 * exactly that. The two arithmetic rules cover any number of targets, one at a time. The rule over the real list of
 * targets covers 4 of them (`loop_iter` 4).
 */

methods {
    function assetsReserves(address, address, ProtocolShareReserve.Schema) external returns (uint256) envfree;
    function getUnreleasedFunds(address, ProtocolShareReserve.Schema, address, address)
        external returns (uint256) envfree;
    function getPercentageDistribution(address, ProtocolShareReserve.Schema) external returns (uint256) envfree;
}

/// After `count` targets: the shares are at most their part of the amount, and each lost less than one unit.
/// `percent` is the sum of their percentages, `paid` the sum of their shares
definition withinRounding(mathint amount, mathint percent, mathint paid, mathint count) returns bool =
    paid * BPS() <= amount * percent && amount * percent - paid * BPS() <= count * (BPS() - 1);

/// A share is the balance times the percentage, rounded down, so it loses less than one unit. It reverts only when that
/// product is above 2^256 - 1. Not a target: 0 (ProtocolShareReserve.sol, `getUnreleasedFunds`)
rule shareIsRoundedDown(address comptroller, ProtocolShareReserve.Schema schema, address destination, address asset) {
    mathint amount = assetsReserves(comptroller, asset, schema);
    mathint percent = getPercentageDistribution(destination, schema);
    uint256 share = getUnreleasedFunds@withrevert(comptroller, schema, destination, asset);
    bool ran = !lastReverted;
    assert ran <=> amount * percent <= max_uint256;
    assert ran => isFloor(share, amount * percent, BPS());
}

/// A share that really is rounded
rule shareIsRoundedDownSatisfy(
    address comptroller, ProtocolShareReserve.Schema schema, address destination, address asset
) {
    mathint amount = assetsReserves(comptroller, asset, schema);
    mathint percent = getPercentageDistribution(destination, schema);
    uint256 share = getUnreleasedFunds(comptroller, schema, destination, asset);
    satisfy share > 0 && share * BPS() < amount * percent;
}

/// Arithmetic: one more target with a share rounded down keeps the bound. It starts at 0 targets, where all is 0
rule oneMoreShareKeepsTheBound(
    uint256 amount, mathint percent, mathint paid, mathint count, uint16 nextPercent, mathint nextShare
) {
    // The bound holds for the targets so far
    require withinRounding(amount, percent, paid, count);
    // How a share is computed, see `shareIsRoundedDown`
    require isFloor(nextShare, amount * nextPercent, BPS());
    assert withinRounding(amount, percent + nextPercent, paid + nextShare, count + 1);
}

rule oneMoreShareKeepsTheBoundSatisfy(
    uint256 amount, mathint percent, mathint paid, mathint count, uint16 nextPercent, mathint nextShare
) {
    // The bound holds for the targets so far
    require withinRounding(amount, percent, paid, count);
    // How a share is computed, see `shareIsRoundedDown`
    require isFloor(nextShare, amount * nextPercent, BPS());
    satisfy percent > 0 && paid > 0 && count == 1 && nextShare > 0 && nextShare * BPS() < amount * nextPercent;
}

/// Arithmetic: at 100% the shares never add up to more than the amount, and what is left is below the number of targets
rule fullSplitLeavesLessThanTargetCount(uint256 amount, mathint paid, mathint count) {
    // At least one target holds the 100%
    require count > 0;
    // The bound after the last target, see `oneMoreShareKeepsTheBound`
    require withinRounding(amount, BPS(), paid, count);
    assert paid <= amount && amount - paid < count;
}

/// 3 targets leave 2, the most they can
rule fullSplitLeavesLessThanTargetCountSatisfy(uint256 amount, mathint paid, mathint count) {
    // The bound after the last target, see `oneMoreShareKeepsTheBound`
    require withinRounding(amount, BPS(), paid, count);
    satisfy count == 3 && paid > 0 && amount - paid == 2;
}

/// The contract's share of the target at position `i`, or 0 when that position is empty or in the other schema
function shareAt(address comptroller, ProtocolShareReserve.Schema schema, address asset, uint256 i) returns mathint {
    if (!isInSchema(schema, i)) {
        return 0;
    }
    address destination = currentContract.distributionTargets[i].destination;
    requireInvariant targetsAreUnique(schema, destination);
    return getUnreleasedFunds(comptroller, schema, destination, asset);
}

function isInSchema(ProtocolShareReserve.Schema schema, uint256 i) returns bool {
    return i < totalDistributions() && currentContract.distributionTargets[i].schema == schema;
}

function countInSchema(ProtocolShareReserve.Schema schema) returns mathint {
    return (isInSchema(schema, 0) ? 1 : 0) + (isInSchema(schema, 1) ? 1 : 0)
        + (isInSchema(schema, 2) ? 1 : 0) + (isInSchema(schema, 3) ? 1 : 0);
}

/// The shares of the real targets of a schema never add up to more than its balance, and at 100% they leave less than
/// the number of its targets (ProtocolShareReserve.sol, `getUnreleasedFunds` and `_ensurePercentages`)
rule sharesOfAllTargetsFitTheBalance(address comptroller, ProtocolShareReserve.Schema schema, address asset) {
    requireInvariant percentagesAddUp(schema);
    mathint amount = assetsReserves(comptroller, asset, schema);
    mathint paid = shareAt(comptroller, schema, asset, 0) + shareAt(comptroller, schema, asset, 1)
        + shareAt(comptroller, schema, asset, 2) + shareAt(comptroller, schema, asset, 3);
    assert paid <= amount;
    assert percentageSum(schema) == 10000 => amount - paid < countInSchema(schema);
    assert percentageSum(schema) == 0 => paid == 0;
}

/// Three targets share an amount that does not divide evenly
rule sharesOfAllTargetsFitTheBalanceSatisfy(address comptroller, ProtocolShareReserve.Schema schema, address asset) {
    requireInvariant percentagesAddUp(schema);
    mathint amount = assetsReserves(comptroller, asset, schema);
    mathint first = shareAt(comptroller, schema, asset, 0);
    mathint second = shareAt(comptroller, schema, asset, 1);
    mathint third = shareAt(comptroller, schema, asset, 2);
    satisfy totalDistributions() == 3 && first > 0 && second > 0 && third > 0 && first + second + third == amount - 1;
}
