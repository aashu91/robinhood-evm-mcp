// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// Test-only Pyth-compatible price feed for local oracle verification.
contract MockPyth {
    struct Price {
        int64 price;
        uint64 conf;
        int32 expo;
        uint256 publishTime;
    }

    address public owner;
    mapping(bytes32 => Price) public prices;

    constructor() {
        owner = msg.sender;
    }

    function setPrice(bytes32 priceId, int64 price, int32 expo) external {
        require(msg.sender == owner, "Not Pyth owner");
        prices[priceId] = Price({
            price: price,
            conf: 0,
            expo: expo,
            publishTime: block.timestamp
        });
    }

    function setPublishTime(bytes32 priceId, uint256 publishTime) external {
        require(msg.sender == owner, "Not Pyth owner");
        prices[priceId].publishTime = publishTime;
    }

    function getPriceUnsafe(bytes32 priceId)
        external
        view
        returns (int64 price, uint64 conf, int32 expo, uint256 publishTime)
    {
        Price memory p = prices[priceId];
        return (p.price, p.conf, p.expo, p.publishTime);
    }

    function getUpdateFee(bytes[] calldata) external pure returns (uint256) {
        return 0;
    }

    function updatePriceFeeds(bytes[] calldata) external payable {}
}
