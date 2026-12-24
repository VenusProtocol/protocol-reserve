import "../helpers/TargetInvariants.spec";
import "../helpers/Rounding.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve: every view returns the right value, and when it reverts.
 *
 * The targets are unique, which is checked in ReserveTargets.spec and used here through `requireInvariant`. Registries
 * are the model in MarketSummary.spec: each gives any answer or reverts.
 *
 * Limits: at most 5 targets, and 5 registries in the list that `getPoolRegistries` returns (`loop_iter` 5).
 */

methods {
    function poolRegistry() external returns (address) envfree;
    function assetsReserves(address, address, ProtocolShareReserve.Schema) external returns (uint256) envfree;
    function totalAdditionalPoolRegistries() external returns (uint256) envfree;
}

/// Entry `i` of the list, address 0 past its end
function registryAt(uint256 i) returns address {
    if (i >= currentContract.additionalPoolRegistries.length) {
        return 0;
    }
    return currentContract.additionalPoolRegistries[i];
}

function schemaIsValidAt(uint256 i) returns bool {
    if (i >= currentContract.distributionTargets.length) {
        return true;
    }
    return currentContract.distributionTargets[i].schema == ProtocolShareReserve.Schema.PROTOCOL_RESERVES
        || currentContract.distributionTargets[i].schema == ProtocolShareReserve.Schema.ADDITIONAL_REVENUE;
}

/// What the lookups of one pair start from
function listIsSound(ProtocolShareReserve.Schema schema, address destination) {
    requireInvariant targetsAreUnique(schema, destination);
    // Solidity never stores a value outside the enum
    require schemaIsValidAt(0) && schemaIsValidAt(1) && schemaIsValidAt(2) && schemaIsValidAt(3) && schemaIsValidAt(4);
}

/// The percentage of entry `i` of the list, 0 past its end
function percentageAt(uint256 i) returns uint16 {
    if (i >= currentContract.distributionTargets.length) {
        return 0;
    }
    return currentContract.distributionTargets[i].percentage;
}

/// Whether entry `i` of the list is this schema and destination
function isTargetAt(uint256 i, ProtocolShareReserve.Schema schema, address destination) returns bool {
    if (i >= currentContract.distributionTargets.length) {
        return false;
    }
    return currentContract.distributionTargets[i].schema == schema
        && currentContract.distributionTargets[i].destination == destination;
}

// ---------------------------------------------------------------- targets

/// The stored percentage of a listed pair, 0 for an unknown one. Never reverts (`getPercentageDistribution`)
rule getPercentageDistributionIsExact(env e, address destination, ProtocolShareReserve.Schema schema, uint256 i) {
    listIsSound(schema, destination);
    // The function takes no value
    require e.msg.value == 0;
    bool listed = targetCount(schema, destination) == 1;
    bool atI = isTargetAt(i, schema, destination);
    uint256 percentage = getPercentageDistribution@withrevert(e, destination, schema);
    bool ran = !lastReverted;
    assert ran;
    assert atI => percentage == percentageAt(i);
    assert !listed => percentage == 0;
}

/// The same destination has another percentage in the other schema
rule getPercentageDistributionIsExactSatisfy(env e, address destination) {
    uint256 spread = getPercentageDistribution(e, destination, ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    uint256 other = getPercentageDistribution(e, destination, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    satisfy spread == 4000 && other == 2500 && destination != 0;
}

/// The share of a listed pair in what is booked for its schema, rounded down, 0 for an unknown pair. Reverts only when
/// amount times percentage does not fit in uint256 (`getUnreleasedFunds`)
rule getUnreleasedFundsIsExact(
    env e, address comptroller, ProtocolShareReserve.Schema schema, address destination, address asset, uint256 i
) {
    listIsSound(schema, destination);
    // The function takes no value
    require e.msg.value == 0;
    bool listed = targetCount(schema, destination) == 1;
    bool atI = isTargetAt(i, schema, destination);
    mathint share = assetsReserves(comptroller, asset, schema) * percentageAt(i);
    uint256 funds = getUnreleasedFunds@withrevert(e, comptroller, schema, destination, asset);
    bool ran = !lastReverted;
    assert atI => (ran <=> share <= max_uint256);
    assert atI && ran => isFloor(funds, share, BPS());
    assert !listed => ran && funds == 0;
}

/// Rounds down
rule getUnreleasedFundsIsExactSatisfy(
    env e, address comptroller, ProtocolShareReserve.Schema schema, address destination, address asset
) {
    listIsSound(schema, destination);
    uint256 funds = getUnreleasedFunds(e, comptroller, schema, destination, asset);
    satisfy assetsReserves(comptroller, asset, schema) == 1001 && isTargetAt(1, schema, destination)
        && percentageAt(1) == 5000 && funds == 500;
}

/// The length of the list of targets (`totalDistributions`)
rule totalDistributionsIsExact() {
    uint256 total = totalDistributions@withrevert();
    bool ran = !lastReverted;
    assert ran && total == currentContract.distributionTargets.length;
}

rule totalDistributionsIsExactSatisfy() {
    satisfy totalDistributions() == 3 && totalAdditionalPoolRegistries() == 1;
}

// ---------------------------------------------------------------- registries

/// The length of the list of additional registries (`totalAdditionalPoolRegistries`)
rule totalAdditionalPoolRegistriesIsExact() {
    uint256 total = totalAdditionalPoolRegistries@withrevert();
    bool ran = !lastReverted;
    assert ran && total == currentContract.additionalPoolRegistries.length;
}

rule totalAdditionalPoolRegistriesIsExactSatisfy() {
    satisfy totalAdditionalPoolRegistries() == 2 && totalDistributions() == 1;
}

/// The primary registry first when it is set, then the additional ones in their order, and nothing more. Never reverts
/// (`getPoolRegistries`)
rule getPoolRegistriesIsExact(env e, uint256 i, uint256 position) {
    // The function takes no value
    require e.msg.value == 0;
    address primary = poolRegistry();
    uint256 length = totalAdditionalPoolRegistries();
    // Scope: the limit in the header. Solidity itself reverts above 2^64 entries
    require length <= 5;
    mathint offset = primary != 0 ? 1 : 0;
    // Names where entry `i` of the additional registries belongs in the result
    require i < length => to_mathint(position) == i + offset;
    address[] registries = getPoolRegistries@withrevert(e);
    bool ran = !lastReverted;
    assert ran;
    assert to_mathint(registries.length) == length + offset;
    assert primary != 0 => registries[0] == primary;
    assert i < length => registries[position] == registryAt(i);
}

rule getPoolRegistriesIsExactSatisfy(env e) {
    address[] registries = getPoolRegistries(e);
    satisfy registries.length == 3 && poolRegistry() != 0 && registries[0] == poolRegistry()
        && registries[1] == registryAt(0) && registries[2] == registryAt(1) && registries[1] != registries[2];
}

/// Whether the additional registry `i` lists the pair
function listsAt(uint256 i, address comptroller, address asset) returns bool {
    return i < currentContract.additionalPoolRegistries.length
        && listedVTokenG[registryAt(i)][comptroller][asset] != 0;
}

/// Whether the additional registry `i` reverts
function failsAt(uint256 i) returns bool {
    return i < currentContract.additionalPoolRegistries.length && registryFailsG[registryAt(i)];
}

/// True exactly when the primary or an additional registry lists the pair. Reverts only when a registry does
/// (`_isMarketRegistered`)
rule isMarketRegisteredIsExact(env e, address comptroller, address asset) {
    // The function takes no value
    require e.msg.value == 0;
    address primary = poolRegistry();
    bool listed = (primary != 0 && listedVTokenG[primary][comptroller][asset] != 0)
        || listsAt(0, comptroller, asset) || listsAt(1, comptroller, asset) || listsAt(2, comptroller, asset)
        || listsAt(3, comptroller, asset) || listsAt(4, comptroller, asset);
    bool fails = (primary != 0 && registryFailsG[primary])
        || failsAt(0) || failsAt(1) || failsAt(2) || failsAt(3) || failsAt(4);
    bool registered = isMarketRegistered@withrevert(e, comptroller, asset);
    bool ran = !lastReverted;
    assert ran => registered == listed;
    assert !fails => ran;
}

/// Only the second additional registry lists the pair
rule isMarketRegisteredIsExactSatisfy(env e, address comptroller, address asset) {
    address primary = poolRegistry();
    bool registered = isMarketRegistered(e, comptroller, asset);
    satisfy registered && primary != 0 && listedVTokenG[primary][comptroller][asset] == 0
        && !listsAt(0, comptroller, asset) && listsAt(1, comptroller, asset);
}
