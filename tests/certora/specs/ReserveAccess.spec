import "../helpers/Ownership.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve: who can change each setting, over every function. The owner and the manager (Ownership.spec),
 * the pool registries, the loop limit, the version and the reentrancy lock.
 *
 * Not here: the targets (ReserveTargets.spec, they need a role from the manager) and the booked amounts (the income and
 * release specs).
 *
 * `releaseFunds` has its own conf, ReserveAccessRelease.conf, with a target that may call back.
 *
 * Limits: lists of at most 4 entries (`loop_iter` 4), at most 2 assets and 2 targets for `releaseFunds`
 * (`loop_iter` 2).
 */

methods {
    function maxLoopsLimit() external returns (uint256) envfree;
    function poolRegistry() external returns (address) envfree;
    function isAdditionalPoolRegistry(address) external returns (bool) envfree;
    function totalAdditionalPoolRegistries() external returns (uint256) envfree;
}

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

/// Entry `i` of the list, address 0 past its end
function registryAt(uint256 i) returns address {
    if (i >= currentContract.additionalPoolRegistries.length) {
        return 0;
    }
    return currentContract.additionalPoolRegistries[i];
}

/// `poolRegistry` changes only in the owner's `setPoolRegistry`, the list and the flags only in the owner's
/// `addPoolRegistry` and `removePoolRegistry`. View and pure functions are filtered: they change nothing
rule registriesChangeOnlyByOwner(env e, method f, calldataarg args, address registry, uint256 i)
filtered { f -> !f.isView && !f.isPure } {
    address owner0 = owner();
    address primary0 = poolRegistry();
    bool flag0 = isAdditionalPoolRegistry(registry);
    uint256 length0 = totalAdditionalPoolRegistries();
    address registryI = registryAt(i);
    f(e, args);
    assert poolRegistry() != primary0 => e.msg.sender == owner0 && f.selector == sig:setPoolRegistry(address).selector;
    assert isAdditionalPoolRegistry(registry) != flag0 || totalAdditionalPoolRegistries() != length0
        || (i < length0 && registryAt(i) != registryI)
        => e.msg.sender == owner0 && (f.selector == sig:addPoolRegistry(address).selector
            || f.selector == sig:removePoolRegistry(address).selector);
}

rule registriesChangeOnlyByOwnerSatisfy(env e, address registry) {
    bool flag0 = isAdditionalPoolRegistry(registry);
    uint256 length0 = totalAdditionalPoolRegistries();
    addPoolRegistry(e, registry);
    satisfy !flag0 && isAdditionalPoolRegistry(registry) && length0 == 1 && totalAdditionalPoolRegistries() == 2
        && e.msg.sender != 0;
}

/// The loop limit never falls. It changes only in the owner's `setMaxLoopsLimit` or in `initialize` on a fresh contract
/// (`_setMaxLoopsLimit`). View and pure functions are filtered: they change nothing
rule limitOnlyRises(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    // The proxy the code runs behind is a deployed contract
    require nativeCodesize[currentContract] != 0;
    address owner0 = owner();
    uint256 limit0 = maxLoopsLimit();
    uint8 version0 = currentContract._initialized;
    f(e, args);
    uint256 limit1 = maxLoopsLimit();
    assert limit1 >= limit0;
    assert limit1 != limit0 => (e.msg.sender == owner0 && f.selector == sig:setMaxLoopsLimit(uint256).selector)
        || (version0 == 0 && f.selector == sig:initialize(address, uint256).selector);
}

rule limitOnlyRisesSatisfy(env e, uint256 limit) {
    uint256 limit0 = maxLoopsLimit();
    setMaxLoopsLimit(e, limit);
    satisfy limit0 == 20 && maxLoopsLimit() == 50 && e.msg.sender != 0;
}

/// The version changes only from 0 to 1 in `initialize`, and no function leaves the contract in the middle of
/// initializing (Initializable.sol, `initializer`). View and pure functions are filtered: they change nothing
rule versionChangesOnlyInInitialize(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    uint8 version0 = currentContract._initialized;
    bool initializing0 = currentContract._initializing;
    f(e, args);
    uint8 version1 = currentContract._initialized;
    assert version1 != version0
        => version0 == 0 && version1 == 1 && f.selector == sig:initialize(address, uint256).selector;
    assert currentContract._initializing == initializing0;
}

rule versionChangesOnlyInInitializeSatisfy(env e, address manager, uint256 limit) {
    uint8 version0 = currentContract._initialized;
    initialize(e, manager, limit);
    satisfy version0 == 0 && currentContract._initialized == 1 && e.msg.sender != 0;
}

/// No function leaves the reentrancy lock closed (ReentrancyGuardUpgradeable.sol, `nonReentrant`). View and pure
/// functions are filtered: they change nothing
rule lockIsNeverLeftClosed(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    uint256 status0 = currentContract._status;
    f(e, args);
    assert currentContract._status == status0 || currentContract._status == 1;
}

/// The lock is used for the first time and is open afterwards
rule lockIsNeverLeftClosedSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 status0 = currentContract._status;
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy status0 == 0 && currentContract._status == 1 && comptroller != 0;
}
