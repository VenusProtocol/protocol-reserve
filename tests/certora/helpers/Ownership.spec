/*
 * Owner and Access Control Manager of the contracts built on AccessControlledV8. Use with `use rule`, all rules.
 *
 * Together: the owner changes only through `acceptOwnership` by the named next owner, through `renounceOwnership` by the
 * owner, or in the one `initialize`. The next owner is named, and the manager replaced, only by the owner or in
 * `initialize`.
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
}

/// Only the owner replaces the manager, and it goes through exactly for a nonzero address. The owner stays
/// (AccessControlledV8.sol, `setAccessControlManager`)
rule setAccessControlManagerIsExact(env e, address manager) {
    address owner0 = owner();
    address pending0 = pendingOwner();
    setAccessControlManager@withrevert(e, manager);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && manager != 0 && e.msg.value == 0;
    assert ran => accessControlManager() == manager && owner() == owner0 && pendingOwner() == pending0;
}

rule setAccessControlManagerIsExactSatisfy(env e, address manager) {
    address manager0 = accessControlManager();
    setAccessControlManager(e, manager);
    satisfy manager0 != 0 && manager != manager0 && accessControlManager() == manager && e.msg.sender != 0;
}

/// `transferOwnership` only names the next owner, and only the owner can call it (Ownable2StepUpgradeable.sol)
rule transferOwnershipOnlyNamesNextOwner(env e, address next) {
    address owner0 = owner();
    transferOwnership@withrevert(e, next);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0;
    assert ran => pendingOwner() == next && owner() == owner0;
}

rule transferOwnershipOnlyNamesNextOwnerSatisfy(env e, address next) {
    address owner0 = owner();
    transferOwnership(e, next);
    satisfy owner0 != 0 && next != 0 && next != owner0 && pendingOwner() == next && owner() == owner0;
}

/// Only the named next owner can accept, and becomes the owner (Ownable2StepUpgradeable.sol)
rule acceptOwnershipNeedsPendingOwner(env e) {
    address pending0 = pendingOwner();
    acceptOwnership@withrevert(e);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == pending0 && e.msg.value == 0;
    assert ran => owner() == e.msg.sender && pendingOwner() == 0;
}

rule acceptOwnershipNeedsPendingOwnerSatisfy(env e) {
    address owner0 = owner();
    acceptOwnership(e);
    satisfy e.msg.sender != 0 && owner0 != e.msg.sender && owner() == e.msg.sender;
}

/// Only the owner can give ownership up, which leaves no owner and no next owner (OwnableUpgradeable.sol)
rule renounceOwnershipNeedsOwner(env e) {
    address owner0 = owner();
    renounceOwnership@withrevert(e);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0;
    assert ran => owner() == 0 && pendingOwner() == 0;
}

rule renounceOwnershipNeedsOwnerSatisfy(env e) {
    address owner0 = owner();
    address pending0 = pendingOwner();
    renounceOwnership(e);
    satisfy owner0 != 0 && pending0 != 0 && owner() == 0 && pendingOwner() == 0;
}

/// Over every function: who can change the owner, the next owner and the manager. `_initialized` goes up only in an
/// `initialize`. View and pure functions are filtered: they change nothing
rule ownerAndManagerChangeOnlyAsAllowed(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    address owner0 = owner();
    address pending0 = pendingOwner();
    address manager0 = accessControlManager();
    uint8 version0 = currentContract._initialized;
    // The code runs at a deployed address. Without code there, OpenZeppelin's `initializer` lets a second call through
    require nativeCodesize[currentContract] != 0;
    f(e, args);
    bool initialized = currentContract._initialized > version0;
    assert owner() != owner0 => initialized
        || (e.msg.sender == pending0 && owner() == pending0 && f.selector == sig:acceptOwnership().selector)
        || (e.msg.sender == owner0 && owner() == 0 && f.selector == sig:renounceOwnership().selector);
    assert pendingOwner() != pending0 => initialized || e.msg.sender == owner0 || e.msg.sender == pending0;
    assert accessControlManager() != manager0 => initialized
        || (e.msg.sender == owner0 && f.selector == sig:setAccessControlManager(address).selector);
}

/// The owner changes hands
rule ownerAndManagerChangeOnlyAsAllowedSatisfy(env e) {
    address owner0 = owner();
    acceptOwnership(e);
    satisfy owner0 != 0 && owner() != owner0 && owner() != 0;
}
