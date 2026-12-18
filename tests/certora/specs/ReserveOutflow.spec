import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";
import "../helpers/ReserveBookedInvariants.spec";

/*
 * ProtocolShareReserve: tokens leave only through `releaseFunds`, only to targets, and only what is booked for the
 * released pool and asset. `tokenSentG` adds up every transfer out of the reserve.
 *
 * Targets may revert, pay the reserve and call back. Standard tokens.
 * Limits: ReserveOutflow.conf has `loop_iter` 3. `releaseFunds` is in ReserveOutflowRelease.conf with `loop_iter` 2:
 * up to 2 assets and 2 targets.
 *
 * The live contract has more targets than these limits (18 on BNB Chain in December 2026). Longer lists are outside these
 * rules. Only the share arithmetic in ReserveShareMath.spec holds for any number.
 */

methods {
    function targetCount(ProtocolShareReserve.Schema, address) external returns (uint256) envfree;
}

function isTarget(address account) returns bool {
    return targetCount(ProtocolShareReserve.Schema.PROTOCOL_RESERVES, account) > 0
        || targetCount(ProtocolShareReserve.Schema.ADDITIONAL_REVENUE, account) > 0;
}

/// Whether the asset is one of the at most 2 in the list
function isInList(address[] assets, address asset) returns bool {
    if (assets.length == 0) {
        return false;
    }
    if (assets.length == 1) {
        return assets[0] == asset;
    }
    return assets[0] == asset || assets[1] == asset;
}

/// Over every function: the reserve pays an account only in `releaseFunds`, and only one that is a target. Its balance
/// falls in no other function (ProtocolShareReserve.sol, `_releaseFund` has the only transfer). Views are filtered
rule tokensLeaveOnlyToTargetsInRelease(env e, method f, calldataarg args, address token, address to)
filtered { f -> !f.isView && !f.isPure } {
    bool wasTarget = isTarget(to);
    mathint sent0 = tokenSentG[token][currentContract][to];
    uint256 balance0 = tokenBalanceG[token][currentContract];
    f(e, args);
    mathint sent1 = tokenSentG[token][currentContract][to];
    assert sent1 >= sent0;
    assert sent1 != sent0 => f.selector == sig:releaseFunds(address, address[]).selector && wasTarget;
    assert tokenBalanceG[token][currentContract] < balance0
        => f.selector == sig:releaseFunds(address, address[]).selector;
}

/// A target is paid
rule tokensLeaveOnlyToTargetsInReleaseSatisfy(env e, address comptroller, address[] assets, address token, address to) {
    mathint sent0 = tokenSentG[token][currentContract][to];
    releaseFunds(e, comptroller, assets);
    satisfy tokenSentG[token][currentContract][to] > sent0 && to != 0;
}

/// Over every function: the reserve never gives anyone an allowance, so nobody can pull tokens out of it
/// (ProtocolShareReserve.sol has no approval). Views are filtered
rule reserveNeverGivesAllowance(env e, method f, calldataarg args, address token, address spender)
filtered { f -> !f.isView && !f.isPure } {
    uint256 allowance0 = tokenAllowanceG[token][currentContract][spender];
    f(e, args);
    assert tokenAllowanceG[token][currentContract][spender] == allowance0;
}

/// A target is paid and has no allowance before or after
rule reserveNeverGivesAllowanceSatisfy(env e, address comptroller, address[] assets, address token, address spender) {
    uint256 allowance0 = tokenAllowanceG[token][currentContract][spender];
    mathint sent0 = tokenSentG[token][currentContract][spender];
    releaseFunds(e, comptroller, assets);
    satisfy allowance0 == 0 && tokenAllowanceG[token][currentContract][spender] == 0
        && tokenSentG[token][currentContract][spender] > sent0;
}

/// A release sends out at most what is booked for this pool and asset, over all receivers together, and nothing of an
/// asset that is not in the list (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseSendsAtMostWhatIsBooked(env e, address comptroller, address[] assets, address asset) {
    // Scope: the limit in the header
    require assets.length <= 2;
    mathint booked0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES)
        + assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint sent0 = sum address to. tokenSentG[asset][currentContract][to];
    releaseFunds(e, comptroller, assets);
    mathint sent1 = sum address to. tokenSentG[asset][currentContract][to];
    assert sent1 - sent0 <= booked0;
    assert !isInList(assets, asset) => sent1 == sent0;
}

/// The whole booked amount goes out, with another asset in the list
rule releaseSendsAtMostWhatIsBookedSatisfy(env e, address comptroller, address[] assets, address asset) {
    mathint booked0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES)
        + assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint sent0 = sum address to. tokenSentG[asset][currentContract][to];
    releaseFunds(e, comptroller, assets);
    mathint sent1 = sum address to. tokenSentG[asset][currentContract][to];
    satisfy assets.length == 2 && assets[0] != assets[1] && assets[1] == asset && booked0 > 0
        && sent1 - sent0 == booked0;
}

/// A release leaves the booked amounts of every other pool and of every asset outside the list as they were
/// (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseLeavesOtherBookedAmounts(
    env e, address comptroller, address[] assets,
    address anyComptroller, address anyAsset, ProtocolShareReserve.Schema schema
) {
    // Scope: the limit in the header
    require assets.length <= 2;
    uint256 booked0 = assetsReserves(anyComptroller, anyAsset, schema);
    uint256 total0 = totalAssetReserve(anyAsset);
    releaseFunds(e, comptroller, assets);
    assert anyComptroller != comptroller || !isInList(assets, anyAsset)
        => assetsReserves(anyComptroller, anyAsset, schema) == booked0;
    assert !isInList(assets, anyAsset) => totalAssetReserve(anyAsset) == total0;
}

/// Another pool has the released asset booked too, and keeps it
rule releaseLeavesOtherBookedAmountsSatisfy(
    env e, address comptroller, address[] assets, address anyComptroller, ProtocolShareReserve.Schema schema
) {
    uint256 booked0 = assetsReserves(comptroller, assets[0], schema);
    uint256 other0 = assetsReserves(anyComptroller, assets[0], schema);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && anyComptroller != comptroller && other0 > 0
        && assetsReserves(anyComptroller, assets[0], schema) == other0
        && assetsReserves(comptroller, assets[0], schema) < booked0;
}
