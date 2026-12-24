/*
 * ResilientOracle model: any nonzero price per asset, or a revert.
 *
 * `updateAssetPrice` switches the asset from its old price to its new one. The two are unrelated, so code that reads a
 * price without refreshing it first works with the old one, and a rule can tell. A rule that cares starts from
 * `!priceRefreshedG[oracle][asset]`. How the oracle finds its price is not checked here.
 */

methods {
    function _.updateAssetPrice(address asset) external => refreshPrice(calledContract, asset) expect void;
    function _.getPrice(address asset) external => priceOf(calledContract, asset) expect uint256;
}

/// All per oracle and asset
ghost mapping(address => mapping(address => bool)) priceRefreshedG;
persistent ghost mapping(address => mapping(address => uint256)) oldPriceG;
persistent ghost mapping(address => mapping(address => uint256)) newPriceG;
persistent ghost mapping(address => mapping(address => bool)) priceFailsG;

function refreshPrice(address oracle, address asset) {
    if (priceFailsG[oracle][asset]) {
        revert();
    }
    priceRefreshedG[oracle][asset] = true;
}

function priceOf(address oracle, address asset) returns uint256 {
    uint256 price = priceRefreshedG[oracle][asset] ? newPriceG[oracle][asset] : oldPriceG[oracle][asset];
    // ResilientOracle reverts instead of returning 0
    if (priceFailsG[oracle][asset] || price == 0) {
        revert();
    }
    return price;
}
