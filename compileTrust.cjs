// compileTrust.cjs
// Node.js script to compile CommunityTrust.sol and supporting contracts using the native JS Solidity compiler

const path = require('path');
const fs = require('fs');
const solc = require('solc');

const contractDir = path.resolve(__dirname, 'contracts');
const sources = [
    'CommunityTrust.sol',
    'MockAsset.sol',
    'PreciousMetalsOracle.sol',
    'MockPriceFeed.sol',
    'MockPyth.sol'
];

const inputSources = {};
for (const file of sources) {
    const filePath = path.join(contractDir, file);
    if (!fs.existsSync(filePath)) {
        console.error(`Contract file not found: ${file}`);
        process.exit(1);
    }
    inputSources[file] = { content: fs.readFileSync(filePath, 'utf8') };
}

const input = {
    language: 'Solidity',
    sources: inputSources,
    settings: {
        // Target Shanghai so artifacts run on Ganache 7.x (no Cancun opcodes such as MCOPY)
        evmVersion: 'shanghai',
        outputSelection: {
            '*': {
                '*': ['abi', 'evm.bytecode']
            }
        }
    }
};

console.log(`Compiling ${sources.join(', ')}... This might take a few seconds.`);
const output = JSON.parse(solc.compile(JSON.stringify(input)));

let hasErrors = false;
if (output.errors) {
    output.errors.forEach(err => {
        if (err.severity === 'error') {
            console.error("Error:", err.formattedMessage);
            hasErrors = true;
        } else {
            console.log("Warning:", err.formattedMessage);
        }
    });
}

if (hasErrors) {
    console.error("Compilation failed due to errors.");
    process.exit(1);
}

const artifacts = [
    ['CommunityTrust.sol', 'CommunityTrust', 'CommunityTrust.json'],
    ['CommunityTrust.sol', 'CommunityTrustFactory', 'CommunityTrustFactory.json'],
    ['MockAsset.sol', 'MockAsset', 'MockAsset.json'],
    ['PreciousMetalsOracle.sol', 'PreciousMetalsOracle', 'PreciousMetalsOracle.json'],
    ['MockPriceFeed.sol', 'MockPriceFeed', 'MockPriceFeed.json'],
    ['MockPyth.sol', 'MockPyth', 'MockPyth.json']
];

for (const [source, contract, outFile] of artifacts) {
    const compiled = output.contracts[source] && output.contracts[source][contract];
    if (!compiled) {
        console.error(`Failed to extract artifact for ${contract}.`);
        process.exit(1);
    }
    fs.writeFileSync(path.resolve(__dirname, outFile), JSON.stringify({
        abi: compiled.abi,
        bytecode: compiled.evm.bytecode.object
    }, null, 2));
}

console.log("✅ Successfully compiled CommunityTrust, MockAsset, PreciousMetalsOracle, and test mocks!");
console.log("Saved compilation outputs to JSON files.");
