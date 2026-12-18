import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve: the loop limit and `initialize`.
 *
 * That the limit only rises, over every function, is in ReserveAccess.spec (`limitOnlyRises`). `setMaxLoopsLimit`
 * rejects a limit of 2^128 - 1 or more. `initialize` has no such check, so no rule claims that bound for every state.
 *
 * Limits: `loop_iter` 4. `implementationStaysLocked` skips `releaseFunds`, the rule `versionChangesOnlyInInitialize`
 * in ReserveAccess.spec checks that it leaves the version as it is.
 */

methods {
    function CORE_POOL_COMPTROLLER() external returns (address) envfree;
    function WBNB() external returns (address) envfree;
    function vBNB() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
    function maxLoopsLimit() external returns (uint256) envfree;
}

/// Only the owner, for a limit above the current one and below 2^128 - 1 (`setMaxLoopsLimit`, `_setMaxLoopsLimit`)
rule setMaxLoopsLimitIsExact(env e, uint256 limit) {
    address owner0 = owner();
    uint256 limit0 = maxLoopsLimit();
    setMaxLoopsLimit@withrevert(e, limit);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0 && limit > limit0 && limit < 2^128 - 1;
    assert ran => maxLoopsLimit() == limit;
}

/// The highest limit the owner can set
rule setMaxLoopsLimitIsExactSatisfy(env e, uint256 limit) {
    uint256 limit0 = maxLoopsLimit();
    setMaxLoopsLimit(e, limit);
    satisfy limit0 == 20 && maxLoopsLimit() == 2^128 - 2 && e.msg.sender != 0;
}

/// Runs exactly on a fresh contract, for a nonzero manager and a limit above 0. Makes the caller the owner, stores the
/// manager and the limit, and opens the reentrancy lock (`initialize`)
rule initializeIsExact(env e, address manager, uint256 limit) {
    // The proxy the code runs behind is a deployed contract. During its constructor a first call passes the same way
    require nativeCodesize[currentContract] != 0;
    uint256 limit0 = maxLoopsLimit();
    bool fresh = currentContract._initialized == 0 && !currentContract._initializing;
    initialize@withrevert(e, manager, limit);
    bool ran = !lastReverted;
    assert ran <=> fresh && e.msg.value == 0 && manager != 0 && limit > limit0;
    assert ran => owner() == e.msg.sender && pendingOwner() == 0 && accessControlManager() == manager
        && maxLoopsLimit() == limit;
    assert ran => currentContract._status == 1 && currentContract._initialized == 1 && !currentContract._initializing;
}

/// Also takes a limit that `setMaxLoopsLimit` would reject
rule initializeIsExactSatisfy(env e, address manager, uint256 limit) {
    address owner0 = owner();
    uint256 limit0 = maxLoopsLimit();
    initialize(e, manager, limit);
    satisfy owner0 == 0 && limit0 == 0 && limit >= 2^128 && maxLoopsLimit() == limit && owner() == e.msg.sender
        && e.msg.sender != 0;
}

/// After one `initialize`, another one reverts whoever calls it (the `initializer` modifier, Initializable.sol)
rule initializeRunsOnce(env e1, env e2, address manager1, uint256 limit1, address manager2, uint256 limit2) {
    initialize(e1, manager1, limit1);
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    initialize@withrevert(e2, manager2, limit2);
    assert lastReverted;
}

/// Also for a call that would be fine on a fresh contract
rule initializeRunsOnceSatisfy(env e1, env e2, address manager1, uint256 limit1, address manager2, uint256 limit2) {
    uint8 version0 = currentContract._initialized;
    initialize(e1, manager1, limit1);
    initialize@withrevert(e2, manager2, limit2);
    satisfy lastReverted && version0 == 0 && manager2 != 0 && limit2 > limit1 && e2.msg.value == 0;
}

/// The implementation behind the proxy is locked by its constructor, and no function unlocks it
/// (`_disableInitializers`). `initialize` is filtered: it always reverts on the locked contract, see
/// `lockedImplementationRejectsInitialize`. `releaseFunds` is filtered as the header says
invariant implementationStaysLocked()
    currentContract._initialized == 255
    filtered {
        f -> f.selector != sig:initialize(address, uint256).selector
            && f.selector != sig:releaseFunds(address, address[]).selector
    }

/// Reachable: the locked contract still takes a call, which changes its owner and not its version
rule implementationStaysLockedSatisfy(env e) {
    requireInvariant implementationStaysLocked();
    address owner0 = owner();
    acceptOwnership(e);
    satisfy currentContract._initialized == 255 && owner() != owner0;
}

/// On the locked implementation `initialize` reverts whoever calls it (Initializable.sol, `initializer`)
rule lockedImplementationRejectsInitialize(env e, address manager, uint256 limit) {
    requireInvariant implementationStaysLocked();
    initialize@withrevert(e, manager, limit);
    assert lastReverted;
}

/// Also for a nonzero manager and limit
rule lockedImplementationRejectsInitializeSatisfy(env e, address manager, uint256 limit) {
    requireInvariant implementationStaysLocked();
    uint256 limit0 = maxLoopsLimit();
    initialize@withrevert(e, manager, limit);
    satisfy lastReverted && manager != 0 && limit > limit0 && e.msg.value == 0;
}

/// The constructor rejects address 0 for every fixed address (ProtocolShareReserve.sol:146 to :148)
invariant addressesAreSet()
    CORE_POOL_COMPTROLLER() != 0 && WBNB() != 0 && vBNB() != 0
    filtered { f -> f.selector != sig:releaseFunds(address, address[]).selector }

/// Three different addresses
rule addressesAreSetSatisfy() {
    requireInvariant addressesAreSet();
    satisfy CORE_POOL_COMPTROLLER() != WBNB() && WBNB() != vBNB() && CORE_POOL_COMPTROLLER() != vBNB();
}
