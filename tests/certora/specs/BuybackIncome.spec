import "../helpers/BuybackInvariants.spec";

/*
 * TokenBuyback: how income is recorded, and the reentrancy lock.
 *
 * ProtocolShareReserve pays the buyback and then calls `updateAssetsState`. While `executeBuyback` runs, the lock makes
 * that call revert, and with it the release that made the payment (`failingTargetStopsTheRelease` in ReserveRelease.spec).
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

/// Only ProtocolShareReserve reports income. The record rises to the balance and never falls
/// (TokenBuyback.sol:206 to :220)
rule updateAssetsStateIsExact(env e, address comptroller, address asset) {
    address reserve = PROTOCOL_SHARE_RESERVE();
    bool locked = currentContract._status == 2;
    uint256 held = tokenBalanceG[asset][currentContract];
    uint256 recorded0 = assetsReserves(asset);
    updateAssetsState@withrevert(e, comptroller, asset);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == reserve && !locked && e.msg.value == 0;
    assert ran && held > recorded0 => assetsReserves(asset) == held;
    assert ran && held <= recorded0 => assetsReserves(asset) == recorded0;
}

rule updateAssetsStateIsExactSatisfy(env e, address comptroller, address asset) {
    uint256 recorded0 = assetsReserves(asset);
    updateAssetsState(e, comptroller, asset);
    satisfy recorded0 > 0 && assetsReserves(asset) > recorded0;
}

/// `updateAssetsState` changes no other record, no usage, and moves no token
rule updateAssetsStateChangesNothingElse(env e, address comptroller, address asset, address other, address anyone) {
    uint256 recorded0 = assetsReserves(other);
    uint256 used0 = usdConsumedInWindow();
    uint256 last0 = lastUpdate();
    uint256 held0 = tokenBalanceG[other][anyone];
    updateAssetsState(e, comptroller, asset);
    assert other != asset => assetsReserves(other) == recorded0;
    assert usdConsumedInWindow() == used0 && lastUpdate() == last0;
    assert tokenBalanceG[other][anyone] == held0;
}

/// Another token also has income that is not recorded yet
rule updateAssetsStateChangesNothingElseSatisfy(env e, address comptroller, address asset, address other) {
    uint256 recorded0 = assetsReserves(asset);
    updateAssetsState(e, comptroller, asset);
    satisfy other != asset && assetsReserves(asset) != recorded0
        && tokenBalanceG[other][currentContract] > assetsReserves(other);
}

/// While the lock is closed, every function that has it reverts, `updateAssetsState` included (`nonReentrant`)
rule lockedFunctionsRevert(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    require currentContract._status == 2; // Scenario under test: one of these functions is running
    f@withrevert(e, args);
    assert lastReverted;
}

/// With the lock open each of them goes through and opens the lock again
rule lockedFunctionsRevertSatisfy(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    f(e, args);
    satisfy currentContract._status == 1;
}

/// The functions without the lock, which a router can call during a buyback, move no token, give no allowance, and
/// change no record, lock or `lastUpdate`. Only `setDailyCapUsd` writes the cap and the usage, and only
/// `setSlippageEventUsd` the threshold. `initialize` is filtered: it reverts on an initialized contract, see
/// `initializeIsExact` in BuybackState.spec
rule unlockedFunctionsKeepBuybackState(
    env e, method f, calldataarg args, address token, address account, address spender
) filtered { f -> canWrite(f) && !hasLock(f) && !isInitialize(f) } {
    uint256 recorded0 = assetsReserves(token);
    uint256 held0 = tokenBalanceG[token][account];
    uint256 allowance0 = tokenAllowanceG[token][account][spender];
    uint256 last0 = lastUpdate();
    uint256 used0 = usdConsumedInWindow();
    uint256 cap0 = dailyCapUsd();
    uint256 threshold0 = slippageEventUsd();
    uint256 status0 = currentContract._status;
    f(e, args);
    assert assetsReserves(token) == recorded0 && lastUpdate() == last0 && currentContract._status == status0;
    assert tokenBalanceG[token][account] == held0 && tokenAllowanceG[token][account][spender] == allowance0;
    assert dailyCapUsd() != cap0 || usdConsumedInWindow() != used0 => isSetCap(f);
    assert slippageEventUsd() != threshold0 => isSetThreshold(f);
}

/// The cap changes while the lock is closed
rule unlockedFunctionsKeepBuybackStateSatisfy(env e, uint256 cap) {
    uint256 cap0 = dailyCapUsd();
    uint256 used0 = usdConsumedInWindow();
    setDailyCapUsd(e, cap);
    satisfy currentContract._status == 2 && dailyCapUsd() != cap0 && usdConsumedInWindow() != used0;
}
