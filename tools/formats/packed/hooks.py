"""What the generic tools ask the codec of the packed blocks (toolkit/snesdis/codec/registry.py)."""

whole = True


def edited_fields(address, data, tree):
    """The blocks and the rows of the world maps hold no address of the ROM that is known. The directory of the maps and the groups of
    enemies do; they are written as source (db/map_directory/data.txt, db/battle_groups/data.txt), and overlay.py brings an edit into them."""
    return []
