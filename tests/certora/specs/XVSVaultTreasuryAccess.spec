import "../helpers/AcmSummary.spec";
import "../helpers/TokenSummary.spec";
import "../helpers/XvsVaultSummary.spec";
import "../helpers/XVSVaultTreasurySetup.spec";
import "../helpers/Ownership.spec";

/*
 * XVSVaultTreasury: the one `initialize`, the locked implementation, and who can change the vault, the owner and the
 * Access Control Manager.
 *
 * The contract has no loop (`loop_iter` 2 covers the permission string of 21 characters).
 */

methods {
    function XVS_ADDRESS() external returns (address) envfree;
}

use invariant initializedContractIsSetUp;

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

/// The owner moves an initialized contract from one vault to another
rule initializedContractIsSetUpSatisfy(env e, address vault) {
    requireInvariant initializedContractIsSetUp();
    address vault0 = xvsVault();
    setXVSVault(e, vault);
    satisfy currentContract._initialized == 1 && vault0 != 0 && vault != vault0 && e.msg.sender != 0;
}

/// `setXVSVault` goes through exactly for the owner with a nonzero address, and changes only the vault
rule setVaultIsExact(env e, address vault) {
    address owner0 = owner();
    address pending0 = pendingOwner();
    address manager0 = accessControlManager();
    setXVSVault@withrevert(e, vault);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && vault != 0 && e.msg.value == 0;
    assert ran => xvsVault() == vault;
    assert owner() == owner0 && pendingOwner() == pending0 && accessControlManager() == manager0;
}

rule setVaultIsExactSatisfy(env e, address vault) {
    address vault0 = xvsVault();
    setXVSVault(e, vault);
    satisfy vault0 != 0 && vault != vault0 && xvsVault() == vault && e.msg.sender != 0;
}

/// Over every function: the vault changes only by the owner's `setXVSVault` or in `initialize`, and never to address 0.
/// `_initialized` changes only in `initialize`, from 0 to 1. View functions are filtered: they change nothing
rule vaultChangesOnlyByOwner(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    address owner0 = owner();
    address vault0 = xvsVault();
    uint8 version0 = currentContract._initialized;
    f(e, args);
    bool initializes = f.selector == sig:initialize(address, address).selector;
    assert xvsVault() != vault0 => xvsVault() != 0 && ((initializes && version0 == 0)
        || (f.selector == sig:setXVSVault(address).selector && e.msg.sender == owner0));
    assert currentContract._initialized != version0
        => initializes && version0 == 0 && currentContract._initialized == 1;
}

/// XVS is sent to the store and the vault stays
rule vaultChangesOnlyByOwnerSatisfy(env e, uint256 amount) {
    address vault0 = xvsVault();
    fundXVSVault(e, amount);
    satisfy amount > 0 && vault0 != 0 && xvsVault() == vault0 && e.msg.sender != owner();
}

/// `initialize` goes through exactly on a fresh proxy with two nonzero addresses. It makes the caller the owner, names
/// no next owner, stores the manager and the vault, and opens the lock
rule initializeIsExact(env e, address manager, address vault) {
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    bool fresh = currentContract._initialized == 0 && !currentContract._initializing;
    initialize@withrevert(e, manager, vault);
    bool ran = !lastReverted;
    assert ran <=> fresh && manager != 0 && vault != 0 && e.msg.value == 0;
    assert ran => owner() == e.msg.sender && pendingOwner() == 0 && accessControlManager() == manager
        && xvsVault() == vault;
    assert ran => currentContract._initialized == 1 && !currentContract._initializing && currentContract._status == 1;
}

rule initializeIsExactSatisfy(env e, address manager, address vault) {
    address owner0 = owner();
    initialize(e, manager, vault);
    satisfy owner0 == 0 && e.msg.sender != 0 && owner() == e.msg.sender && xvsVault() == vault && vault != manager;
}

/// After one `initialize`, another one reverts whoever calls it (the `initializer` modifier, Initializable.sol)
rule initializeRunsOnce(env e1, env e2, address manager1, address vault1, address manager2, address vault2) {
    initialize(e1, manager1, vault1);
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    initialize@withrevert(e2, manager2, vault2);
    assert lastReverted;
}

/// The second call has valid arguments
rule initializeRunsOnceSatisfy(env e1, env e2, address manager1, address vault1, address manager2, address vault2) {
    initialize(e1, manager1, vault1);
    initialize@withrevert(e2, manager2, vault2);
    satisfy lastReverted && manager2 != 0 && vault2 != 0 && e2.msg.value == 0;
}

/// The implementation behind the proxy is locked by its constructor, and no function unlocks it
/// (`_disableInitializers`). `initialize` is filtered: it always reverts there, see
/// `lockedImplementationRejectsInitialize`
invariant implementationStaysLocked()
    currentContract._initialized == 255
    filtered { f -> f.selector != sig:initialize(address, address).selector }

/// The locked contract still takes a call, which changes its owner and not its version
rule implementationStaysLockedSatisfy(env e) {
    requireInvariant implementationStaysLocked();
    acceptOwnership(e);
    satisfy currentContract._initialized == 255;
}

/// On the locked implementation `initialize` reverts whoever calls it (Initializable.sol, `initializer`)
rule lockedImplementationRejectsInitialize(env e, address manager, address vault) {
    requireInvariant implementationStaysLocked();
    initialize@withrevert(e, manager, vault);
    assert lastReverted;
}

/// Also for valid arguments
rule lockedImplementationRejectsInitializeSatisfy(env e, address manager, address vault) {
    requireInvariant implementationStaysLocked();
    initialize@withrevert(e, manager, vault);
    satisfy lastReverted && manager != 0 && vault != 0 && e.msg.value == 0;
}

/// The constructor rejects address 0 for XVS (XVSVaultTreasury.sol:41)
invariant xvsIsSet()
    XVS_ADDRESS() != 0;

/// On an initialized contract
rule xvsIsSetSatisfy() {
    requireInvariant xvsIsSet();
    satisfy XVS_ADDRESS() != xvsVault() && xvsVault() != 0;
}
