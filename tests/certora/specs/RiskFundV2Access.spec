import "../helpers/TokenSummary.spec";
import "../helpers/Ownership.spec";

/*
 * RiskFundV2: who can change the base asset, the shortfall contract, the owner and the Access Control Manager.
 *
 * This version has no `initialize`: the live proxy was set up by an earlier version. So nothing is said about how the
 * owner was first set, and no function of this version changes `_initialized`. On the implementation contract, where
 * nothing was set up, the owner stays address 0. The contract has no loop, so `loop_iter` 2 cuts nothing off.
 * RiskFundV2Harness only adds a view of the initializer version.
 */

methods {
    function convertibleBaseAsset() external returns (address) envfree;
    function shortfall() external returns (address) envfree;
    function maxLoopsLimit() external returns (uint256) envfree;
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

/// `setConvertibleBaseAsset` goes through exactly for the owner with a nonzero address, and changes only the base asset
rule setBaseAssetIsExact(env e, address asset) {
    address owner0 = owner();
    address shortfall0 = shortfall();
    setConvertibleBaseAsset@withrevert(e, asset);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && asset != 0 && e.msg.value == 0;
    assert ran => convertibleBaseAsset() == asset && shortfall() == shortfall0;
}

rule setBaseAssetIsExactSatisfy(env e, address asset) {
    address asset0 = convertibleBaseAsset();
    setConvertibleBaseAsset(e, asset);
    satisfy asset0 != 0 && asset != asset0 && convertibleBaseAsset() == asset && e.msg.sender != 0;
}

/// `setShortfallContractAddress` goes through exactly for the owner with a nonzero address, and changes only the
/// shortfall contract
rule setShortfallIsExact(env e, address newShortfall) {
    address owner0 = owner();
    address asset0 = convertibleBaseAsset();
    setShortfallContractAddress@withrevert(e, newShortfall);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && newShortfall != 0 && e.msg.value == 0;
    assert ran => shortfall() == newShortfall && convertibleBaseAsset() == asset0;
}

rule setShortfallIsExactSatisfy(env e, address newShortfall) {
    address shortfall0 = shortfall();
    setShortfallContractAddress(e, newShortfall);
    satisfy shortfall0 != 0 && newShortfall != shortfall0 && shortfall() == newShortfall && e.msg.sender != 0;
}

/// Over every function: the base asset and the shortfall contract change only by the owner's own setter and never to
/// address 0. The old loop limit and `_initialized` never change. View functions are filtered: they change nothing
rule settingsChangeOnlyByOwner(env e, method f, calldataarg args) filtered { f -> !f.isView && !f.isPure } {
    address owner0 = owner();
    address asset0 = convertibleBaseAsset();
    address shortfall0 = shortfall();
    uint256 limit0 = maxLoopsLimit();
    uint8 version0 = currentContract._initialized;
    f(e, args);
    assert convertibleBaseAsset() != asset0 => e.msg.sender == owner0 && convertibleBaseAsset() != 0
        && f.selector == sig:setConvertibleBaseAsset(address).selector;
    assert shortfall() != shortfall0 => e.msg.sender == owner0 && shortfall() != 0
        && f.selector == sig:setShortfallContractAddress(address).selector;
    assert maxLoopsLimit() == limit0 && currentContract._initialized == version0;
}

/// The shortfall contract takes funds on an initialized proxy, and both settings stay
rule settingsChangeOnlyByOwnerSatisfy(env e, address comptroller, uint256 amount) {
    address asset0 = convertibleBaseAsset();
    address shortfall0 = shortfall();
    transferReserveForAuction(e, comptroller, amount);
    satisfy amount > 0 && asset0 != 0 && convertibleBaseAsset() == asset0 && shortfall() == shortfall0
        && currentContract._initialized == 1;
}
