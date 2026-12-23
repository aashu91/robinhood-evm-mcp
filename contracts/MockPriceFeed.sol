// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// Test-only Chainlink AggregatorV3-compatible price feed for local oracle verification.
contract MockPriceFeed {
    address public owner;
    int256 public answer;
    uint8 public feedDecimals;
    string public feedDescription;
    uint80 public roundId = 1;
    uint256 public startedAt;
    uint256 public updatedAt;

    constructor(int256 _answer, uint8 _decimals, string memory _description) {
        owner = msg.sender;
        answer = _answer;
        feedDecimals = _decimals;
        feedDescription = _description;
        startedAt = block.timestamp;
        updatedAt = block.timestamp;
    }

    function setAnswer(int256 _answer) external {
        require(msg.sender == owner, "Not feed owner");
        require(_answer > 0, "Answer must be positive");
        answer = _answer;
        roundId += 1;
        startedAt = block.timestamp;
        updatedAt = block.timestamp;
    }

    function setUpdatedAt(uint256 _updatedAt) external {
        require(msg.sender == owner, "Not feed owner");
        updatedAt = _updatedAt;
    }

    function setDecimals(uint8 _decimals) external {
        require(msg.sender == owner, "Not feed owner");
        feedDecimals = _decimals;
    }

    function decimals() external view returns (uint8) {
        return feedDecimals;
    }

    function description() external view returns (string memory) {
        return feedDescription;
    }

    function version() external pure returns (uint256) {
        return 1;
    }

    function latestRoundData()
        external
        view
        returns (uint80, int256, uint256, uint256, uint80)
    {
        return (roundId, answer, startedAt, updatedAt, roundId);
    }
}
