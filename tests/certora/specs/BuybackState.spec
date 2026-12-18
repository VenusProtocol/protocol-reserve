import "../helpers/BuybackInvariants.spec";

/*
 * TokenBuyback: what always holds between transactions, and that `initialize` sets it up once.
 *
 * The invariants are in BuybackInvariants.spec. Together they say: no allowance is left, the usage is within a nonzero
 * cap, `lastUpdate` is not in the future, and the recorded balances are never above the real ones.
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function owner() external returns (address) envfree;
}

use invariant noAllowanceLeft;
use invariant uninitializedIsBlank;
use invariant settingsAreNonzero;
use invariant usageWithinCap;
use invariant lastUpdateNotAhead;
use invariant recordedWithinBalance;
use invariant addressesAreSet;

/// The router really used an allowance and left a part of it
rule noAllowanceLeftSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    mathint sent0 = tokenSentG[tokenIn][currentContract][router];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    mathint pulled = tokenSentG[tokenIn][currentContract][router] - sent0;
    satisfy pulled > 0 && pulled < amountIn && tokenAllowanceG[tokenIn][currentContract][router] == 0;
}

/// A blank contract exists and leaves that state
rule uninitializedIsBlankSatisfy(env e, address manager, uint256 cap, uint256 threshold) {
    requireInvariant uninitializedIsBlank();
    uint8 version0 = currentContract._initialized;
    initialize(e, manager, cap, threshold);
    satisfy version0 == 0 && owner() != 0 && accessControlManager() != 0;
}

/// Both settings change on an initialized contract
rule settingsAreNonzeroSatisfy(env e1, env e2, uint256 cap, uint256 threshold) {
    requireInvariant settingsAreNonzero();
    uint256 cap0 = dailyCapUsd();
    uint256 threshold0 = slippageEventUsd();
    setDailyCapUsd(e1, cap);
    setSlippageEventUsd(e2, threshold);
    satisfy currentContract._initialized == 1 && cap != cap0 && threshold != threshold0;
}

/// A buyback fills the cap to the last unit
rule usageWithinCapSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant usageWithinCap();
    uint256 used0 = usdConsumedInWindow();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy used0 > 0 && usdConsumedInWindow() > used0 && usdConsumedInWindow() == dailyCapUsd();
}

/// A buyback moves `lastUpdate` forward
rule lastUpdateNotAheadSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant lastUpdateNotAhead(e.block.timestamp);
    uint256 last0 = lastUpdate();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy last0 > 0 && lastUpdate() > last0;
}

/// After a buyback with a rest of the input token left
rule recordedWithinBalanceSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    requireInvariant recordedWithinBalance(tokenIn);
    uint256 recorded0 = assetsReserves(tokenIn);
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy assetsReserves(tokenIn) > 0 && assetsReserves(tokenIn) < recorded0;
}

// ---------------------------------------------------------------- initialize

/// `initialize` goes through exactly on a blank contract with nonzero settings, and sets all of them
/// (TokenBuyback.sol:172 to :185)
rule initializeIsExact(env e, address manager, uint256 cap, uint256 threshold) {
    requireInvariant uninitializedIsBlank();
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    bool blank = currentContract._initialized == 0 && !currentContract._initializing;
    initialize@withrevert(e, manager, cap, threshold);
    bool ran = !lastReverted;
    assert ran <=> blank && manager != 0 && cap != 0 && threshold != 0 && e.msg.value == 0;
    assert ran => currentContract._initialized == 1 && !currentContract._initializing && currentContract._status == 1;
    assert ran => owner() == e.msg.sender && accessControlManager() == manager;
    assert ran => dailyCapUsd() == cap && slippageEventUsd() == threshold && lastUpdate() == e.block.timestamp
        && usdConsumedInWindow() == 0;
}

rule initializeIsExactSatisfy(env e, address manager, uint256 cap, uint256 threshold) {
    requireInvariant uninitializedIsBlank();
    require nativeCodesize[currentContract] != 0; // The proxy is a deployed contract
    initialize(e, manager, cap, threshold);
    satisfy cap > threshold && owner() != 0 && lastUpdate() > 0;
}

/// After one `initialize`, another one reverts whoever calls it (the `initializer` modifier, Initializable.sol)
rule initializeRunsOnce(
    env e1, env e2, address manager1, uint256 cap1, uint256 threshold1, address manager2, uint256 cap2,
    uint256 threshold2
) {
    initialize(e1, manager1, cap1, threshold1);
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    initialize@withrevert(e2, manager2, cap2, threshold2);
    assert lastReverted;
}

/// The second call has good arguments
rule initializeRunsOnceSatisfy(
    env e1, env e2, address manager1, uint256 cap1, uint256 threshold1, address manager2, uint256 cap2,
    uint256 threshold2
) {
    initialize(e1, manager1, cap1, threshold1);
    require nativeCodesize[currentContract] != 0; // The proxy is a deployed contract
    initialize@withrevert(e2, manager2, cap2, threshold2);
    satisfy lastReverted && manager2 != 0 && cap2 != 0 && threshold2 != 0 && e2.msg.value == 0;
}

/// Each fixed address is its own contract
rule addressesAreSetSatisfy() {
    requireInvariant addressesAreSet();
    satisfy DESTINATION() != BASE_ASSET() && DESTINATION() != PROTOCOL_SHARE_RESERVE()
        && RESILIENT_ORACLE() != BASE_ASSET() && RESILIENT_ORACLE() != DESTINATION();
}

/// The implementation behind the proxy is locked by its constructor, and no function unlocks it
/// (`_disableInitializers`). `initialize` is filtered: it always reverts there, see
/// `lockedImplementationRejectsInitialize`
invariant implementationStaysLocked()
    currentContract._initialized == 255
    filtered { f -> !harnessOnly(f) && !isInitialize(f) }

/// The locked contract still takes a call, which changes its owner and not its version
rule implementationStaysLockedSatisfy(env e) {
    requireInvariant implementationStaysLocked();
    address owner0 = owner();
    acceptOwnership(e);
    satisfy currentContract._initialized == 255 && owner() != owner0;
}

/// On the locked implementation `initialize` reverts whoever calls it (Initializable.sol, `initializer`)
rule lockedImplementationRejectsInitialize(env e, address manager, uint256 cap, uint256 threshold) {
    requireInvariant implementationStaysLocked();
    initialize@withrevert(e, manager, cap, threshold);
    assert lastReverted;
}

/// Also for good arguments
rule lockedImplementationRejectsInitializeSatisfy(env e, address manager, uint256 cap, uint256 threshold) {
    requireInvariant implementationStaysLocked();
    initialize@withrevert(e, manager, cap, threshold);
    satisfy lastReverted && manager != 0 && cap != 0 && threshold != 0 && e.msg.value == 0;
}
