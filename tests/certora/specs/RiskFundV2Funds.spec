import "../helpers/TokenSummary.spec";

/*
 * RiskFundV2: how tokens leave it. Only the shortfall contract can take the base asset for an auction, and only the
 * owner can sweep. Who can change the base asset, the shortfall contract and the owner is in RiskFundV2Access.spec.
 *
 * Tokens are the standard ones of TokenSummary.spec. The contract has no loop, so `loop_iter` 2 cuts
 * nothing off.
 */

methods {
    function convertibleBaseAsset() external returns (address) envfree;
    function shortfall() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function getPoolsBaseAssetReserves(address) external returns (uint256) envfree;
}

/// `transferReserveForAuction` goes through exactly for the shortfall contract, up to the balance, while the lock is
/// open. It sends the exact amount of the base asset there, returns it, and moves nothing else
rule auctionTransferIsExact(env e, address comptroller, uint256 amount, address anyToken, address account) {
    address asset = convertibleBaseAsset();
    address receiver = shortfall();
    // Scope: the base asset is set. An unset one has no code, so the real call reverts, which the token model does not
    // know
    require asset != 0;
    uint256 balance0 = tokenBalanceG[asset][currentContract];
    uint256 receiverBalance0 = tokenBalanceG[asset][receiver];
    uint256 otherBalance0 = tokenBalanceG[anyToken][account];
    mathint sent0 = tokenSentG[asset][currentContract][receiver];
    bool open = currentContract._status != 2;
    uint256 returned = transferReserveForAuction@withrevert(e, comptroller, amount);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0 && open && e.msg.sender == receiver && receiver != 0 && amount <= balance0
        && !tokenFailsG[asset];
    assert ran => returned == amount && tokenSentG[asset][currentContract][receiver] == sent0 + amount;
    assert ran && receiver != currentContract => tokenBalanceG[asset][currentContract] == balance0 - amount
        && tokenBalanceG[asset][receiver] == receiverBalance0 + amount;
    assert anyToken != asset || (account != currentContract && account != receiver)
        => tokenBalanceG[anyToken][account] == otherBalance0;
    assert ran => currentContract._status == 1;
}

/// Part of the balance goes to the shortfall contract
rule auctionTransferIsExactSatisfy(env e, address comptroller, uint256 amount) {
    address asset = convertibleBaseAsset();
    uint256 balance0 = tokenBalanceG[asset][currentContract];
    uint256 returned = transferReserveForAuction(e, comptroller, amount);
    satisfy asset != 0 && shortfall() != currentContract && returned > 0 && balance0 > amount
        && tokenBalanceG[asset][currentContract] == balance0 - amount;
}

/// `sweepToken` goes through exactly for the owner, with a nonzero token, receiver and amount up to the balance, while
/// the lock is open. It sends the exact amount to the named receiver and moves nothing else
rule sweepIsExact(env e, address token, address to, uint256 amount, address anyToken, address account) {
    uint256 balance0 = tokenBalanceG[token][currentContract];
    uint256 receiverBalance0 = tokenBalanceG[token][to];
    uint256 otherBalance0 = tokenBalanceG[anyToken][account];
    mathint sent0 = tokenSentG[token][currentContract][to];
    address owner0 = owner();
    bool open = currentContract._status != 2;
    sweepToken@withrevert(e, token, to, amount);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0 && open && e.msg.sender == owner0 && token != 0 && to != 0 && amount != 0
        && amount <= balance0 && !tokenFailsG[token];
    assert ran => tokenSentG[token][currentContract][to] == sent0 + amount;
    assert ran && to != currentContract => tokenBalanceG[token][currentContract] == balance0 - amount
        && tokenBalanceG[token][to] == receiverBalance0 + amount;
    assert anyToken != token || (account != currentContract && account != to)
        => tokenBalanceG[anyToken][account] == otherBalance0;
    assert ran => currentContract._status == 1;
}

/// The owner sweeps part of the base asset to someone other than the shortfall contract
rule sweepIsExactSatisfy(env e, address to, uint256 amount) {
    address asset = convertibleBaseAsset();
    uint256 balance0 = tokenBalanceG[asset][currentContract];
    sweepToken(e, asset, to, amount);
    satisfy to != shortfall() && to != currentContract && e.msg.sender != 0 && balance0 > amount
        && tokenBalanceG[asset][currentContract] == balance0 - amount;
}

/// Over every function: a token leaves only as the base asset to the shortfall contract, at its own request, or by the
/// owner's sweep. Nobody ever gets an allowance. View functions are filtered: they change nothing
rule fundsLeaveOnlyToShortfallOrBySweep(env e, method f, calldataarg args, address token, address receiver)
    filtered { f -> !f.isView && !f.isPure }
{
    address asset0 = convertibleBaseAsset();
    address shortfall0 = shortfall();
    address owner0 = owner();
    uint256 balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][receiver];
    uint256 allowance0 = tokenAllowanceG[token][currentContract][receiver];
    f(e, args);
    bool toAuction = f.selector == sig:transferReserveForAuction(address, uint256).selector && token == asset0
        && e.msg.sender == shortfall0;
    bool swept = f.selector == sig:sweepToken(address, address, uint256).selector && e.msg.sender == owner0;
    assert tokenSentG[token][currentContract][receiver] != sent0 => swept || (toAuction && receiver == shortfall0);
    assert tokenBalanceG[token][currentContract] != balance0 => swept || toAuction;
    assert tokenAllowanceG[token][currentContract][receiver] == allowance0;
}

/// The shortfall contract, which is not the owner, takes all of the base asset
rule fundsLeaveOnlyToShortfallOrBySweepSatisfy(env e, address comptroller, uint256 amount) {
    address asset = convertibleBaseAsset();
    uint256 balance0 = tokenBalanceG[asset][currentContract];
    transferReserveForAuction(e, comptroller, amount);
    satisfy e.msg.sender != owner() && balance0 > 0 && tokenBalanceG[asset][currentContract] == 0;
}

/// No pool ever has reserves of its own, and asking never reverts (`getPoolsBaseAssetReserves`)
rule poolReservesAreAlwaysZero(address comptroller) {
    uint256 reserves;
    reserves = getPoolsBaseAssetReserves@withrevert(comptroller);
    bool ran = !lastReverted;
    assert ran && reserves == 0;
}

/// Also while the fund holds the base asset
rule poolReservesAreAlwaysZeroSatisfy(address comptroller) {
    satisfy getPoolsBaseAssetReserves(comptroller) == 0 && comptroller != 0
        && tokenBalanceG[convertibleBaseAsset()][currentContract] > 0;
}

definition hasLock(method f) returns bool =
    f.selector == sig:transferReserveForAuction(address, uint256).selector
    || f.selector == sig:sweepToken(address, address, uint256).selector;

/// While one of the two functions that move tokens runs, both revert (`nonReentrant`)
rule closedLockRejectsBoth(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    // Scenario: one of them is running (2 is the entered value of the guard)
    require currentContract._status == 2;
    f@withrevert(e, args);
    assert lastReverted;
}

/// With the lock open each goes through, and leaves the lock open
rule closedLockRejectsBothSatisfy(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    uint256 status0 = currentContract._status;
    f(e, args);
    satisfy status0 == 1 && currentContract._status == 1;
}
