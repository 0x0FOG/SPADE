function _tryHexToUint(bytes1 char) private pure returns (bool, uint8) {
    uint8 c = uint8(char);
    unchecked {
        // Case 0-9
        if (47 < c && c < 58) {
            return (true, c - 48);
        }
        // Case A-F
        else if (64 < c && c < 71) {
            return (true, c - 55);
        }
        // Case a-f
        else if (96 < c && c < 103) {
            return (true, c - 87);
        }
        // Else: not a hex char
        else {
            return (false, 0);
        }
    }
}