import "../helpers/BuybackInvariants.spec";
import "../helpers/Ownership.spec";

/*
 * TokenBuyback: who can change each setting and record, the exact setters, and the owner and manager.
 *
 * `executeBuyback`, `forwardBaseAsset`, `sweepToken` and `updateAssetsState` have their caller checks in
 * BuybackExecute.spec, BuybackOutflow.spec and BuybackIncome.spec, the usage has it in BuybackCap.spec.
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

use rule setAccessControlManagerIsExact;
use rule setAccessControlManagerIsExactSatisfy;
use rule transferOwnershipOnlyNamesNextOwner;
use rule transferOwnershipOnlyNamesNextOwnerSatisfy;
use rule acceptOwnershipNeedsPendingOwner;
use rule acceptOwnershipNeedsPendingOwnerSatisfy;
use rule renounceOwnershipNeedsOwner;
use rule renounceOwnershipNeedsOwnerSatisfy;
use rule ownerAndManagerChangeOnlyAsAllowed;
use rule ownerAndManagerChangeOnlyAsAllowedSatisfy;

/// `setDailyCapUsd` needs the permission and a nonzero cap. It sets the cap and lowers a usage above it to the cap
/// (TokenBuyback.sol:351 to :359)
rule setDailyCapUsdIsExact(env e, uint256 cap) {
    bool allowed = aclAllows(e.msg.sender, "setDailyCapUsd(uint256)");
    uint256 used0 = usdConsumedInWindow();
    uint256 last0 = lastUpdate();
    setDailyCapUsd@withrevert(e, cap);
    bool ran = !lastReverted;
    assert ran <=> allowed && cap != 0 && e.msg.value == 0;
    assert ran => dailyCapUsd() == cap && lastUpdate() == last0;
    assert ran => usdConsumedInWindow() == (used0 > cap ? cap : used0);
}

rule setDailyCapUsdIsExactSatisfy(env e, uint256 cap) {
    uint256 used0 = usdConsumedInWindow();
    uint256 cap0 = dailyCapUsd();
    setDailyCapUsd(e, cap);
    satisfy used0 > cap && cap0 > used0 && usdConsumedInWindow() == cap;
}

/// `setSlippageEventUsd` needs the permission and a nonzero threshold (TokenBuyback.sol:365 to :370)
rule setSlippageEventUsdIsExact(env e, uint256 threshold) {
    bool allowed = aclAllows(e.msg.sender, "setSlippageEventUsd(uint256)");
    setSlippageEventUsd@withrevert(e, threshold);
    bool ran = !lastReverted;
    assert ran <=> allowed && threshold != 0 && e.msg.value == 0;
    assert ran => slippageEventUsd() == threshold;
}

rule setSlippageEventUsdIsExactSatisfy(env e, uint256 threshold) {
    uint256 threshold0 = slippageEventUsd();
    setSlippageEventUsd(e, threshold);
    satisfy threshold0 != 0 && slippageEventUsd() != threshold0;
}

/// `setAllowedRouter` needs the owner and a nonzero router, and changes only that router
/// (TokenBuyback.sol:313 to :317)
rule setAllowedRouterIsExact(env e, address router, bool allowed, address other) {
    address owner0 = owner();
    bool other0 = allowedRouters(other);
    setAllowedRouter@withrevert(e, router, allowed);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && router != 0 && e.msg.value == 0;
    assert ran => allowedRouters(router) == allowed;
    assert ran && other != router => allowedRouters(other) == other0;
}

/// A router is taken off the list while another one stays
rule setAllowedRouterIsExactSatisfy(env e, address router, address other) {
    bool listed0 = allowedRouters(router);
    setAllowedRouter(e, router, false);
    satisfy listed0 && !allowedRouters(router) && allowedRouters(other) && e.msg.sender != 0;
}

/// Over every function: who can change the router list, the cap and the threshold. `_initialized` goes up only in
/// `initialize`
rule settingsChangeOnlyAsAllowed(env e, method f, calldataarg args, address router) filtered { f -> canWrite(f) } {
    // A call back is one of these functions with its own sender, so it has its own turn here
    require !routerCallsBackG;
    // The proxy the code runs behind is a deployed contract. Without code, `initialize` could run a second time
    require nativeCodesize[currentContract] != 0;
    bool maySetCap = aclAllows(e.msg.sender, "setDailyCapUsd(uint256)");
    bool maySetThreshold = aclAllows(e.msg.sender, "setSlippageEventUsd(uint256)");
    address owner0 = owner();
    bool listed0 = allowedRouters(router);
    uint256 cap0 = dailyCapUsd();
    uint256 threshold0 = slippageEventUsd();
    uint8 version0 = currentContract._initialized;
    f(e, args);
    bool initialized = currentContract._initialized > version0;
    assert allowedRouters(router) != listed0 => isSetRouter(f) && e.msg.sender == owner0;
    assert dailyCapUsd() != cap0 => initialized || (isSetCap(f) && maySetCap);
    assert slippageEventUsd() != threshold0 => initialized || (isSetThreshold(f) && maySetThreshold);
}

/// A caller with the permission who is not the owner
rule settingsChangeOnlyAsAllowedSatisfy(env e, uint256 cap) {
    uint256 cap0 = dailyCapUsd();
    setDailyCapUsd(e, cap);
    satisfy cap0 != 0 && dailyCapUsd() > cap0 && e.msg.sender != owner();
}

/// Over every function: who can change a recorded balance
rule recordsChangeOnlyAsAllowed(env e, method f, calldataarg args, address token) filtered { f -> canWrite(f) } {
    bool mayExecute = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool mayForward = aclAllows(e.msg.sender, "forwardBaseAsset(address,uint256)");
    address owner0 = owner();
    uint256 recorded0 = assetsReserves(token);
    f(e, args);
    assert assetsReserves(token) != recorded0 => (isExecute(f) && mayExecute)
        || (isForward(f) && mayForward && token == BASE_ASSET())
        || (isSweep(f) && e.msg.sender == owner0)
        || (isUpdateAssets(f) && e.msg.sender == PROTOCOL_SHARE_RESERVE() && assetsReserves(token) > recorded0);
}

/// Through a sweep by the owner
rule recordsChangeOnlyAsAllowedSatisfy(env e, address token, address to, uint256 amount) {
    uint256 recorded0 = assetsReserves(token);
    sweepToken(e, token, to, amount);
    satisfy assetsReserves(token) != recorded0 && assetsReserves(token) > 0 && e.msg.sender != 0;
}

/// Over every function: the version goes only from 0 to 1, and only in `initialize`. The rules that let a call with a
/// raised version change the owner, the manager and the settings build on this
rule versionChangesOnlyInInitialize(env e, method f, calldataarg args) filtered { f -> canWrite(f) } {
    uint8 version0 = currentContract._initialized;
    bool initializing0 = currentContract._initializing;
    f(e, args);
    uint8 version1 = currentContract._initialized;
    assert version1 != version0 => version0 == 0 && version1 == 1 && isInitialize(f);
    assert currentContract._initializing == initializing0;
}

rule versionChangesOnlyInInitializeSatisfy(env e, address manager, uint256 cap, uint256 threshold) {
    uint8 version0 = currentContract._initialized;
    initialize(e, manager, cap, threshold);
    satisfy version0 == 0 && currentContract._initialized == 1;
}
