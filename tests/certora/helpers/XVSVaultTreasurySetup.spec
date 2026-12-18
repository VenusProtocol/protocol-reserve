/*
 * What always holds for an initialized XVSVaultTreasury. Checked in XVSVaultTreasuryAccess.spec, and used by
 * XVSVaultTreasuryFunds.spec through `requireInvariant`.
 */

methods {
    function xvsVault() external returns (address) envfree;
}

/// On the live proxy the vault and the Access Control Manager are set, and the reentrancy lock is open between
/// transactions (XVSVaultTreasury.sol, `initialize` and `_setXVSVault`, AccessControlledV8.sol)
invariant initializedContractIsSetUp()
    currentContract._initialized == 1 => xvsVault() != 0 && currentContract._accessControlManager != 0
        && currentContract._status == 1;
