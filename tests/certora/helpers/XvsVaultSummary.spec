/*
 * The XVS vault, as XVSVaultTreasury asks it: any store address per vault, 0 included, or a revert. A view function, so
 * it changes nothing.
 */

methods {
    function _.xvsStore() external => vaultStore(calledContract) expect address;
}

persistent ghost mapping(address => address) xvsStoreG;
persistent ghost mapping(address => bool) vaultFailsG;

function vaultStore(address vault) returns address {
    if (vaultFailsG[vault]) {
        revert();
    }
    return xvsStoreG[vault];
}
