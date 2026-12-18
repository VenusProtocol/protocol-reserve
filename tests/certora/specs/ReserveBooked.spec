import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";
import "../helpers/ReserveBookedInvariants.spec";

/*
 * ProtocolShareReserve: the booked amounts always match their total, the reserve always holds them, and only income and
 * releases change them. Also what the reentrancy lock covers, which is what the target model in DestinationSummary.spec
 * builds on.
 *
 * Models: any Access Control Manager answer, any comptroller and registry, standard tokens, targets that may revert and
 * call back.
 * Limits: ReserveBooked.conf has `loop_iter` 3 (3 targets, configs and registries). `releaseFunds` is checked in
 * ReserveBookedRelease.conf with `loop_iter` 2 (2 assets, 2 targets). ReserveRelease.spec has the accounting of one
 * asset with 4 targets.
 *
 * The live contract has more targets than these limits (18 on BNB Chain in December 2026). Longer lists are outside these
 * rules. Only the share arithmetic in ReserveShareMath.spec holds for any number.
 */

methods {
    function totalDistributions() external returns (uint256) envfree;
    function CORE_POOL_COMPTROLLER() external returns (address) envfree;
}

use invariant totalIsSumOfBooked;
use invariant balanceCoversBooked;

definition isLocked(method f) returns bool =
    f.selector == sig:addOrUpdateDistributionConfigs(ProtocolShareReserve.DistributionConfig[]).selector
    || f.selector == sig:releaseFunds(address, address[]).selector
    || f.selector == sig:updateAssetsState(address, address, IProtocolShareReserve.IncomeType).selector;

/// Income arrives for one pool while another pool already has some booked
rule totalIsSumOfBookedSatisfy(env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType) {
    requireInvariant totalIsSumOfBooked(asset);
    ProtocolShareReserve.Schema schema;
    uint256 total0 = totalAssetReserve(asset);
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    updateAssetsState(e, comptroller, asset, incomeType);
    uint256 booked1 = assetsReserves(comptroller, asset, schema);
    satisfy booked0 == 0 && booked1 > 0 && total0 > 0 && totalAssetReserve(asset) == total0 + booked1;
}

/// New income is booked up to the whole balance
rule balanceCoversBookedSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    requireInvariant balanceCoversBooked(asset);
    uint256 total0 = totalAssetReserve(asset);
    updateAssetsState(e, comptroller, asset, incomeType);
    uint256 total1 = totalAssetReserve(asset);
    satisfy total0 > 0 && total1 > total0 && total1 == tokenBalanceG[asset][currentContract];
}

/// The reentrancy lock is never left closed (ReentrancyGuardUpgradeable.sol, `_nonReentrantAfter`)
invariant lockIsOpenBetweenCalls()
    currentContract._status != 2;

/// A locked function ran, did its work, and left the lock open
rule lockIsOpenBetweenCallsSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 total0 = totalAssetReserve(asset);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy totalAssetReserve(asset) > total0 && currentContract._status == 1;
}

/// Over every function: only `updateAssetsState` raises a booked amount or a total, and only `releaseFunds` lowers one.
/// View functions are filtered: they change nothing
rule bookedChangesOnlyByIncomeAndRelease(
    env e, method f, calldataarg args, address comptroller, address asset, ProtocolShareReserve.Schema schema
) filtered { f -> !f.isView && !f.isPure } {
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    uint256 total0 = totalAssetReserve(asset);
    f(e, args);
    uint256 booked1 = assetsReserves(comptroller, asset, schema);
    uint256 total1 = totalAssetReserve(asset);
    assert booked1 > booked0 || total1 > total0
        => f.selector == sig:updateAssetsState(address, address, IProtocolShareReserve.IncomeType).selector;
    assert booked1 < booked0 || total1 < total0 => f.selector == sig:releaseFunds(address, address[]).selector;
}

/// A booked amount goes up
rule bookedChangesOnlyByIncomeAndReleaseSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    ProtocolShareReserve.Schema schema;
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy booked0 > 0 && assetsReserves(comptroller, asset, schema) > booked0;
}

/// While the lock is closed the three locked functions revert, so a target or token cannot call back into them
/// (ProtocolShareReserve.sol, `nonReentrant`)
rule lockedFunctionsRevertWhileLocked(env e, method f, calldataarg args) filtered { f -> isLocked(f) } {
    // The case this rule is about
    require currentContract._status == 2;
    f@withrevert(e, args);
    assert lastReverted;
}

/// The closed lock alone stops the call: the core pool with nothing to book passes every other check
rule lockedFunctionsRevertWhileLockedSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 status0 = currentContract._status;
    updateAssetsState@withrevert(e, comptroller, asset, incomeType);
    bool reverted = lastReverted;
    satisfy reverted && status0 == 2 && e.msg.value == 0 && asset != 0
        && comptroller == CORE_POOL_COMPTROLLER()
        && isComptrollerG[comptroller] && !comptrollerFailsG[comptroller]
        && tokenBalanceG[asset][currentContract] == 0;
}

/// Whether position `i` of the list of targets holds exactly this entry. An empty position holds none
function targetIs(uint256 i, ProtocolShareReserve.Schema schema, uint16 percentage, address destination) returns bool {
    if (i >= totalDistributions()) {
        return false;
    }
    return currentContract.distributionTargets[i].schema == schema
        && currentContract.distributionTargets[i].percentage == percentage
        && currentContract.distributionTargets[i].destination == destination;
}

/// A function without the lock changes no booked amount and not the lock, and no target unless it is
/// `removeDistributionConfig`. `initialize` opens the lock, once. This is why DestinationSummary.spec runs only
/// `removeDistributionConfig` as a call back
rule unlockedFunctionsTouchNoBookedAmount(
    env e, method f, calldataarg args, address comptroller, address asset, ProtocolShareReserve.Schema schema,
    uint256 i, ProtocolShareReserve.Schema targetSchema, uint16 percentage, address destination
) filtered { f -> !f.isView && !f.isPure && !isLocked(f) } {
    // A deployed contract has code. Without code `initializer` would let a second call through
    require nativeCodesize[currentContract] != 0;
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    uint256 total0 = totalAssetReserve(asset);
    uint256 status0 = currentContract._status;
    uint8 version0 = currentContract._initialized;
    uint256 length0 = totalDistributions();
    bool wasListed = targetIs(i, targetSchema, percentage, destination);
    f(e, args);
    bool isListed = targetIs(i, targetSchema, percentage, destination);
    assert assetsReserves(comptroller, asset, schema) == booked0 && totalAssetReserve(asset) == total0;
    assert currentContract._status != status0
        => f.selector == sig:initialize(address, uint256).selector && version0 == 0;
    assert totalDistributions() != length0 || isListed != wasListed
        => f.selector == sig:removeDistributionConfig(ProtocolShareReserve.Schema, address).selector;
}

/// `removeDistributionConfig` does its work while the lock is closed, with amounts booked
rule unlockedFunctionsTouchNoBookedAmountSatisfy(
    env e, ProtocolShareReserve.Schema schema, address destination, address asset
) {
    uint256 length0 = totalDistributions();
    removeDistributionConfig(e, schema, destination);
    satisfy currentContract._status == 2 && totalDistributions() == length0 - 1 && length0 == 3
        && totalAssetReserve(asset) > 0;
}
