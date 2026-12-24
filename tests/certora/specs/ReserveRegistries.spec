import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve, the pool registries: `poolRegistry`, the list `additionalPoolRegistries` and the flags
 * `isAdditionalPoolRegistry` agree with each other, and what the three setters do.
 *
 * Who can change them, over every function, is in ReserveAccess.spec. The invariants skip `releaseFunds`: the rule
 * `registriesChangeOnlyByOwner` there checks that it leaves every registry value and the loop limit as they are.
 *
 * Limits: at most 4 additional registries (`loop_iter` 4).
 */

methods {
    function owner() external returns (address) envfree;
    function maxLoopsLimit() external returns (uint256) envfree;
    function poolRegistry() external returns (address) envfree;
    function isAdditionalPoolRegistry(address) external returns (bool) envfree;
    function totalAdditionalPoolRegistries() external returns (uint256) envfree;
    function registryCount(address) external returns (uint256) envfree;
}

definition isRelease(method f) returns bool = f.selector == sig:releaseFunds(address, address[]).selector;

/// Entry `i` of the list, address 0 past its end
function registryAt(uint256 i) returns address {
    if (i >= currentContract.additionalPoolRegistries.length) {
        return 0;
    }
    return currentContract.additionalPoolRegistries[i];
}

// ---------------------------------------------------------------- what always holds

/// A flagged registry is in the list exactly once, any other address is not in it
/// (`addPoolRegistry`, `removePoolRegistry`)
invariant flagMatchesList(address registry)
    registryCount(registry) == (isAdditionalPoolRegistry(registry) ? 1 : 0)
    filtered { f -> !isRelease(f) }

/// Two registries are listed and flagged
rule flagMatchesListSatisfy(env e, address registry, address other) {
    requireInvariant flagMatchesList(registry);
    requireInvariant flagMatchesList(other);
    addPoolRegistry(e, registry);
    satisfy registry != other && registryCount(registry) == 1 && registryCount(other) == 1
        && totalAdditionalPoolRegistries() == 2;
}

/// The primary registry is never an additional one (`setPoolRegistry`, `addPoolRegistry`)
invariant primaryIsNotAdditional()
    !isAdditionalPoolRegistry(poolRegistry())
    filtered { f -> !isRelease(f) }

/// An additional registry becomes the primary one after it was removed
rule primaryIsNotAdditionalSatisfy(env e1, env e2, address registry) {
    requireInvariant primaryIsNotAdditional();
    bool additional0 = isAdditionalPoolRegistry(registry);
    removePoolRegistry(e1, registry);
    setPoolRegistry(e2, registry);
    satisfy additional0 && poolRegistry() == registry && !isAdditionalPoolRegistry(registry);
}

/// Address 0 is never an additional registry (`addPoolRegistry`)
invariant zeroIsNotAdditional()
    !isAdditionalPoolRegistry(0)
    filtered { f -> !isRelease(f) }

/// The owner's attempt to add address 0 fails while there is room in the list
rule zeroIsNotAdditionalSatisfy(env e) {
    address owner0 = owner();
    address primary0 = poolRegistry();
    uint256 length0 = totalAdditionalPoolRegistries();
    uint256 limit = maxLoopsLimit();
    addPoolRegistry@withrevert(e, 0);
    satisfy lastReverted && e.msg.sender == owner0 && e.msg.value == 0 && primary0 != 0 && length0 == 1 && limit == 10;
}

/// The number of additional registries stays within the loop limit (`addPoolRegistry`, `_ensureMaxLoops`)
invariant registriesWithinLimit()
    totalAdditionalPoolRegistries() <= maxLoopsLimit()
    filtered { f -> !isRelease(f) }

/// The list is filled up to the limit
rule registriesWithinLimitSatisfy(env e, address registry) {
    requireInvariant registriesWithinLimit();
    addPoolRegistry(e, registry);
    satisfy totalAdditionalPoolRegistries() == 2 && maxLoopsLimit() == 2;
}

// ---------------------------------------------------------------- setPoolRegistry

/// Only the owner, for an address that is neither 0 nor an additional registry. Only `poolRegistry` changes
/// (`setPoolRegistry`)
rule setPoolRegistryIsExact(env e, address registry, address anyRegistry, uint256 i) {
    address owner0 = owner();
    bool additional = isAdditionalPoolRegistry(registry);
    bool anyFlag0 = isAdditionalPoolRegistry(anyRegistry);
    uint256 length0 = totalAdditionalPoolRegistries();
    address registryI = registryAt(i);

    setPoolRegistry@withrevert(e, registry);
    bool ran = !lastReverted;

    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0 && registry != 0 && !additional;
    assert ran => poolRegistry() == registry;
    assert isAdditionalPoolRegistry(anyRegistry) == anyFlag0 && totalAdditionalPoolRegistries() == length0
        && registryAt(i) == registryI;
}

rule setPoolRegistryIsExactSatisfy(env e, address registry) {
    address primary0 = poolRegistry();
    setPoolRegistry(e, registry);
    satisfy primary0 != 0 && primary0 != registry && poolRegistry() == registry && e.msg.sender != 0
        && totalAdditionalPoolRegistries() == 1;
}

// ---------------------------------------------------------------- addPoolRegistry

/// Only the owner, for a nonzero address that is not a registry yet, while the list has room. The registry goes to the
/// end of the list, nothing else changes (`addPoolRegistry`, `_ensureMaxLoops`)
rule addPoolRegistryIsExact(env e, address registry, address anyRegistry, uint256 i) {
    address owner0 = owner();
    address primary0 = poolRegistry();
    bool additional = isAdditionalPoolRegistry(registry);
    bool anyFlag0 = isAdditionalPoolRegistry(anyRegistry);
    uint256 length0 = totalAdditionalPoolRegistries();
    uint256 limit = maxLoopsLimit();
    address registryI = registryAt(i);
    // Scope: the limit in the header. Solidity itself reverts above 2^64 entries
    require length0 <= 4;

    addPoolRegistry@withrevert(e, registry);
    bool ran = !lastReverted;

    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0 && registry != 0 && registry != primary0 && !additional
        && length0 + 1 <= limit;
    assert ran => isAdditionalPoolRegistry(registry) && to_mathint(totalAdditionalPoolRegistries()) == length0 + 1
        && registryAt(length0) == registry;
    assert poolRegistry() == primary0;
    assert anyRegistry != registry => isAdditionalPoolRegistry(anyRegistry) == anyFlag0;
    assert i < length0 => registryAt(i) == registryI;
}

/// The list is full, so the owner's new registry is turned away
rule addPoolRegistryIsExactSatisfy(env e, address registry) {
    address owner0 = owner();
    address primary0 = poolRegistry();
    bool additional = isAdditionalPoolRegistry(registry);
    uint256 length0 = totalAdditionalPoolRegistries();
    uint256 limit = maxLoopsLimit();
    addPoolRegistry@withrevert(e, registry);
    satisfy lastReverted && e.msg.sender == owner0 && e.msg.value == 0 && registry != 0 && registry != primary0
        && !additional && length0 == 3 && limit == 3;
}

// ---------------------------------------------------------------- removePoolRegistry

/// Only the owner, for an additional registry. That one leaves the list and loses its flag, every other one stays
/// (`removePoolRegistry`)
rule removePoolRegistryIsExact(env e, address registry, address other) {
    requireInvariant flagMatchesList(registry);
    address owner0 = owner();
    address primary0 = poolRegistry();
    bool additional = isAdditionalPoolRegistry(registry);
    uint256 length0 = totalAdditionalPoolRegistries();
    bool otherFlag0 = isAdditionalPoolRegistry(other);
    uint256 otherCount0 = registryCount(other);

    removePoolRegistry@withrevert(e, registry);
    bool ran = !lastReverted;

    assert ran <=> e.msg.sender == owner0 && e.msg.value == 0 && additional;
    assert ran => !isAdditionalPoolRegistry(registry) && registryCount(registry) == 0
        && to_mathint(totalAdditionalPoolRegistries()) == length0 - 1;
    assert poolRegistry() == primary0;
    assert other != registry => isAdditionalPoolRegistry(other) == otherFlag0 && registryCount(other) == otherCount0;
}

/// The first of three registries leaves, and the last one takes its place
rule removePoolRegistryIsExactSatisfy(env e, address registry) {
    requireInvariant flagMatchesList(registry);
    uint256 length0 = totalAdditionalPoolRegistries();
    address first = registryAt(0);
    address last = registryAt(2);
    removePoolRegistry(e, registry);
    satisfy length0 == 3 && first == registry && last != registry && registryAt(0) == last
        && totalAdditionalPoolRegistries() == 2;
}
