import "../helpers/TargetInvariants.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve, the list of distribution targets: what always holds for it, what
 * `addOrUpdateDistributionConfigs` and `removeDistributionConfig` do to it, and who can change it.
 *
 * The manager, markets, registries, tokens and targets are the models in the imported helpers. A target may call back
 * and remove a target while `releaseFunds` runs (DestinationSummary.spec).
 *
 * Limits: at most 4 targets and 4 configs in one call (`loop_iter` 4), at most 2 assets and 2 targets for
 * `releaseFunds` (ReserveTargetsRelease.conf, `loop_iter` 2). The exact rules take 1 and 2 configs in one call. The
 * invariants take any list within the limits.
 *
 * The live contract has more targets than these limits (18 on BNB Chain in December 2026). Longer lists are outside these
 * rules. Only the share arithmetic in ReserveShareMath.spec holds for any number.
 */

methods {
    function getPercentageDistribution(address, ProtocolShareReserve.Schema) external returns (uint256) envfree;
}

use invariant percentagesAddUp;
use invariant targetsAreUnique;
use invariant targetsAreNonzero;
use invariant targetsWithinLimit;

definition isAddOrUpdate(method f) returns bool =
    f.selector == sig:addOrUpdateDistributionConfigs(ProtocolShareReserve.DistributionConfig[]).selector;

definition isRemove(method f) returns bool =
    f.selector == sig:removeDistributionConfig(ProtocolShareReserve.Schema, address).selector;

definition isRelease(method f) returns bool = f.selector == sig:releaseFunds(address, address[]).selector;

/// Entry `i` of the list. Past its end: address 0, the first schema and 0%
function destinationAt(uint256 i) returns address {
    if (i >= currentContract.distributionTargets.length) {
        return 0;
    }
    return currentContract.distributionTargets[i].destination;
}

function schemaAt(uint256 i) returns ProtocolShareReserve.Schema {
    if (i >= currentContract.distributionTargets.length) {
        return ProtocolShareReserve.Schema.PROTOCOL_RESERVES;
    }
    return currentContract.distributionTargets[i].schema;
}

function percentageAt(uint256 i) returns uint16 {
    if (i >= currentContract.distributionTargets.length) {
        return 0;
    }
    return currentContract.distributionTargets[i].percentage;
}

function schemaIsValidAt(uint256 i) returns bool {
    return schemaAt(i) == ProtocolShareReserve.Schema.PROTOCOL_RESERVES
        || schemaAt(i) == ProtocolShareReserve.Schema.ADDITIONAL_REVENUE;
}

/// What holds before a change that the exact rules look at
function listIsSound() {
    requireInvariant percentagesAddUp(ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    requireInvariant percentagesAddUp(ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    // Solidity never stores a value outside the enum
    require schemaIsValidAt(0) && schemaIsValidAt(1) && schemaIsValidAt(2) && schemaIsValidAt(3);
}

// ---------------------------------------------------------------- the invariants are reachable

/// Two targets share one schema
rule percentagesAddUpSatisfy(
    env e, ProtocolShareReserve.DistributionConfig[] configs, ProtocolShareReserve.Schema schema
) {
    requireInvariant percentagesAddUp(schema);
    addOrUpdateDistributionConfigs(e, configs);
    satisfy percentageSum(schema) == 10000 && totalDistributions() == 2
        && schemaAt(0) == schema && schemaAt(1) == schema
        && percentageAt(0) == 6000 && percentageAt(1) == 4000;
}

/// One call names the same new pair twice, and it is listed once
rule targetsAreUniqueSatisfy(env e, ProtocolShareReserve.DistributionConfig[] configs) {
    uint256 count0 = targetCount(configs[0].schema, configs[0].destination);
    addOrUpdateDistributionConfigs(e, configs);
    satisfy configs.length == 2 && configs[0].schema == configs[1].schema
        && configs[0].destination == configs[1].destination && configs[0].percentage != configs[1].percentage
        && count0 == 0 && targetCount(configs[0].schema, configs[0].destination) == 1;
}

/// Address 0 is turned away by an allowed caller's call that is fine otherwise
rule targetsAreNonzeroSatisfy(env e, ProtocolShareReserve.DistributionConfig[] configs) {
    bool allowed = aclAllows(e.msg.sender, "addOrUpdateDistributionConfigs(DistributionConfig[])");
    bool locked = currentContract._status == 2;
    uint256 length0 = totalDistributions();
    uint256 limit = maxLoopsLimit();
    addOrUpdateDistributionConfigs@withrevert(e, configs);
    satisfy lastReverted && allowed && !locked && e.msg.value == 0 && length0 == 0 && limit == 10
        && configs.length == 1 && configs[0].destination == 0 && configs[0].percentage == 10000;
}

/// The list is filled up to the limit
rule targetsWithinLimitSatisfy(env e, ProtocolShareReserve.DistributionConfig[] configs) {
    uint256 length0 = totalDistributions();
    addOrUpdateDistributionConfigs(e, configs);
    satisfy length0 == 1 && totalDistributions() == 2 && maxLoopsLimit() == 2;
}

// ---------------------------------------------------------------- addOrUpdateDistributionConfigs

/// One config: when it goes through, and the whole list afterwards. A listed pair gets the new percentage in its place,
/// a new pair goes to the end, no other target changes (`addOrUpdateDistributionConfigs`, `_ensurePercentages`,
/// `_ensureMaxLoops`)
rule addOrUpdateOneIsExact(env e, ProtocolShareReserve.DistributionConfig[] configs, uint256 i) {
    // Scope: one config. Two are in `addOrUpdateTwoIsExact`
    require configs.length == 1;
    ProtocolShareReserve.Schema schema = configs[0].schema;
    address destination = configs[0].destination;
    uint16 percentage = configs[0].percentage;
    listIsSound();
    requireInvariant targetsAreUnique(schema, destination);

    bool allowed = aclAllows(e.msg.sender, "addOrUpdateDistributionConfigs(DistributionConfig[])");
    bool locked = currentContract._status == 2;
    bool listed = targetCount(schema, destination) == 1;
    mathint sum1 = percentageSum(schema) - getPercentageDistribution(destination, schema) + percentage;
    uint256 length0 = totalDistributions();
    mathint length1 = listed ? length0 : length0 + 1;
    uint256 limit = maxLoopsLimit();
    address destinationI = destinationAt(i);
    ProtocolShareReserve.Schema schemaI = schemaAt(i);
    uint16 percentageI = percentageAt(i);

    addOrUpdateDistributionConfigs@withrevert(e, configs);
    bool ran = !lastReverted;

    assert ran <=> e.msg.value == 0 && allowed && !locked && destination != 0 && (sum1 == 0 || sum1 == 10000)
        && length1 <= limit;
    assert ran => to_mathint(totalDistributions()) == length1;
    assert ran && i < length0 => destinationAt(i) == destinationI && schemaAt(i) == schemaI;
    assert ran && i < length0 => percentageAt(i)
        == (schemaI == schema && destinationI == destination ? percentage : percentageI);
    assert ran && !listed => destinationAt(length0) == destination && schemaAt(length0) == schema
        && percentageAt(length0) == percentage;
}

/// The only target of a schema goes from 100% to 0 while another target stays at 100% of the other schema
rule addOrUpdateOneIsExactSatisfy(env e, ProtocolShareReserve.DistributionConfig[] configs) {
    listIsSound();
    uint256 length0 = totalDistributions();
    uint16 percentage0 = percentageAt(1);
    addOrUpdateDistributionConfigs(e, configs);
    satisfy configs.length == 1 && length0 == 2 && totalDistributions() == 2 && percentage0 == 10000
        && percentageAt(1) == 0 && percentageAt(0) == 10000 && destinationAt(0) == destinationAt(1);
}

/// Two configs: each pair ends with its own percentage and listed once. When both name the same pair the second one
/// wins. No other target changes (`addOrUpdateDistributionConfigs`)
rule addOrUpdateTwoIsExact(env e, ProtocolShareReserve.DistributionConfig[] configs, uint256 i) {
    // Scope: two configs
    require configs.length == 2;
    ProtocolShareReserve.Schema schemaA = configs[0].schema;
    address destinationA = configs[0].destination;
    ProtocolShareReserve.Schema schemaB = configs[1].schema;
    address destinationB = configs[1].destination;
    requireInvariant targetsAreUnique(schemaA, destinationA);
    requireInvariant targetsAreUnique(schemaB, destinationB);

    bool samePair = schemaA == schemaB && destinationA == destinationB;
    bool allowed = aclAllows(e.msg.sender, "addOrUpdateDistributionConfigs(DistributionConfig[])");
    mathint addedA = targetCount(schemaA, destinationA) == 1 ? 0 : 1;
    mathint addedB = samePair || targetCount(schemaB, destinationB) == 1 ? 0 : 1;
    uint256 length0 = totalDistributions();
    address destinationI = destinationAt(i);
    ProtocolShareReserve.Schema schemaI = schemaAt(i);
    uint16 percentageI = percentageAt(i);
    bool named = (schemaI == schemaA && destinationI == destinationA)
        || (schemaI == schemaB && destinationI == destinationB);

    addOrUpdateDistributionConfigs(e, configs);

    assert allowed && destinationA != 0 && destinationB != 0;
    assert to_mathint(totalDistributions()) == length0 + addedA + addedB;
    assert targetCount(schemaB, destinationB) == 1
        && getPercentageDistribution(destinationB, schemaB) == configs[1].percentage;
    assert !samePair => targetCount(schemaA, destinationA) == 1
        && getPercentageDistribution(destinationA, schemaA) == configs[0].percentage;
    assert i < length0 => destinationAt(i) == destinationI && schemaAt(i) == schemaI
        && (named || percentageAt(i) == percentageI);
}

/// The only target of a schema gives 40% to a new one
rule addOrUpdateTwoIsExactSatisfy(env e, ProtocolShareReserve.DistributionConfig[] configs) {
    uint256 length0 = totalDistributions();
    uint16 percentage0 = percentageAt(0);
    addOrUpdateDistributionConfigs(e, configs);
    satisfy configs.length == 2 && length0 == 1 && totalDistributions() == 2 && percentage0 == 10000
        && percentageAt(0) == 6000 && percentageAt(1) == 4000 && schemaAt(0) == schemaAt(1);
}

// ---------------------------------------------------------------- removeDistributionConfig

/// Runs exactly for an allowed caller and a listed pair at 0%, also while `releaseFunds` runs. Only that pair leaves
/// the list, every other target keeps its percentage (`removeDistributionConfig`)
rule removeIsExact(
    env e, ProtocolShareReserve.Schema schema, address destination,
    ProtocolShareReserve.Schema otherSchema, address otherDestination
) {
    listIsSound();
    requireInvariant targetsAreUnique(schema, destination);
    requireInvariant targetsAreUnique(otherSchema, otherDestination);

    bool allowed = aclAllows(e.msg.sender, "removeDistributionConfig(Schema,address)");
    bool listed = targetCount(schema, destination) == 1;
    uint256 percentage = getPercentageDistribution(destination, schema);
    uint256 length0 = totalDistributions();
    uint256 otherCount = targetCount(otherSchema, otherDestination);
    uint256 otherPercentage = getPercentageDistribution(otherDestination, otherSchema);

    removeDistributionConfig@withrevert(e, schema, destination);
    bool ran = !lastReverted;

    assert ran <=> e.msg.value == 0 && allowed && listed && percentage == 0;
    assert ran => to_mathint(totalDistributions()) == length0 - 1 && targetCount(schema, destination) == 0;
    assert ran && (otherSchema != schema || otherDestination != destination)
        => targetCount(otherSchema, otherDestination) == otherCount
        && getPercentageDistribution(otherDestination, otherSchema) == otherPercentage;
}

/// The first of three targets leaves, and the last one, at 100%, takes its place
rule removeIsExactSatisfy(env e, ProtocolShareReserve.Schema schema, address destination) {
    listIsSound();
    uint256 length0 = totalDistributions();
    address first = destinationAt(0);
    address last = destinationAt(2);
    removeDistributionConfig(e, schema, destination);
    satisfy length0 == 3 && totalDistributions() == 2 && first == destination && last != destination
        && destinationAt(0) == last && percentageAt(0) == 10000;
}

// ---------------------------------------------------------------- who can change the list

/// Over every function: the list changes only in the two setters, for a caller the manager allows with the exact string
/// of that setter, or in `releaseFunds` when a target calls back. View and pure functions are filtered: they change
/// nothing
rule targetsChangeOnlyWithRole(env e, method f, calldataarg args, uint256 i)
filtered { f -> !f.isView && !f.isPure } {
    bool canAdd = aclAllows(e.msg.sender, "addOrUpdateDistributionConfigs(DistributionConfig[])");
    bool canRemove = aclAllows(e.msg.sender, "removeDistributionConfig(Schema,address)");
    uint256 length0 = totalDistributions();
    address destinationI = destinationAt(i);
    ProtocolShareReserve.Schema schemaI = schemaAt(i);
    uint16 percentageI = percentageAt(i);

    f(e, args);

    bool changed = totalDistributions() != length0 || (i < length0
        && (destinationAt(i) != destinationI || schemaAt(i) != schemaI || percentageAt(i) != percentageI));
    assert changed => (isAddOrUpdate(f) && canAdd) || (isRemove(f) && canRemove) || (isRelease(f) && targetCallsBackG);
}

/// A caller with only one of the two roles removes a target
rule targetsChangeOnlyWithRoleSatisfy(env e, ProtocolShareReserve.Schema schema, address destination) {
    bool canAdd = aclAllows(e.msg.sender, "addOrUpdateDistributionConfigs(DistributionConfig[])");
    uint256 length0 = totalDistributions();
    removeDistributionConfig(e, schema, destination);
    satisfy !canAdd && length0 == 2 && totalDistributions() == 1 && destination != 0;
}

/// When nobody holds the role to remove a target, no target can change the list by calling back while `releaseFunds`
/// runs (`removeDistributionConfig`, `_checkAccessAllowed`)
rule releaseKeepsTargetsWithoutRole(env e, address comptroller, address[] assets, uint256 i) {
    string removeSig = "removeDistributionConfig(Schema,address)";
    bytes32 removeHash = keccak256(removeSig);
    // Scenario under test: the role is given to nobody
    require forall address m. forall address a. !aclAllowedG[m][currentContract][a][removeHash];
    uint256 length0 = totalDistributions();
    address destinationI = destinationAt(i);
    ProtocolShareReserve.Schema schemaI = schemaAt(i);
    uint16 percentageI = percentageAt(i);

    releaseFunds(e, comptroller, assets);

    assert totalDistributions() == length0;
    assert i < length0 => destinationAt(i) == destinationI && schemaAt(i) == schemaI && percentageAt(i) == percentageI;
}

/// A target is paid, calls back in vain, and stays listed
rule releaseKeepsTargetsWithoutRoleSatisfy(env e, address comptroller, address[] assets) {
    string removeSig = "removeDistributionConfig(Schema,address)";
    bytes32 removeHash = keccak256(removeSig);
    // Scenario under test: the role is given to nobody
    require forall address m. forall address a. !aclAllowedG[m][currentContract][a][removeHash];
    address target = destinationAt(0);
    mathint notices0 = noticesG[target][comptroller][assets[0]];
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && targetCallsBackG && totalDistributions() == 1
        && noticesG[target][comptroller][assets[0]] == notices0 + 1;
}
