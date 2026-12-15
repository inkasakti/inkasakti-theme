import Icon from "../common/Icon";
import { tData, useTranslation } from "../../translation";
import { useEffect, useState, useMemo } from "react";
import { fetchItemGroups } from "../../api/ItemGroup";
import usePOSSessionStore from "../../store/posSessionStore";

const ItemGroup = ({ selectedGroup, onChangeGroup }) => {
  const { __ } = useTranslation();
  const [allItemGroups, setAllItemGroups] = useState([]);
  // POS Profile item_groups restriction (PP-04) — empty = unrestricted.
  const allowedGroups = usePOSSessionStore((s) => s.itemGroups);

  useEffect(() => {
    fetchItemGroups().then((data) => setAllItemGroups(data ?? []));
  }, []);

  const itemGroups = useMemo(
    () =>
      allowedGroups.length
        ? allItemGroups.filter((row) => allowedGroups.includes(row.item_group))
        : allItemGroups,
    [allItemGroups, allowedGroups],
  );

  // If the currently selected category falls outside a newly-applied
  // restriction, fall back to "All" (which itself is already group-restricted
  // server-side via get_items/search_item's pos_profile param).
  useEffect(() => {
    if (selectedGroup && allowedGroups.length && !allowedGroups.includes(selectedGroup)) {
      onChangeGroup("");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allowedGroups, selectedGroup]);

  return (
    <div className="pos-category-row pos-scroll" role="tablist" aria-label={__("Item Group")}>
      <button
        type="button"
        role="tab"
        aria-selected={selectedGroup === ""}
        className={`pos-category-chip ${selectedGroup === "" ? "active" : ""}`}
        onClick={() => onChangeGroup("")}
      >
        <Icon name="grid" />
        <span>Semua</span>
      </button>

      {itemGroups.map((row) => (
        <button
          type="button"
          role="tab"
          key={row.item_group}
          aria-selected={selectedGroup === row.item_group}
          className={`pos-category-chip ${selectedGroup === row.item_group ? "active" : ""}`}
          onClick={() => onChangeGroup(row.item_group)}
        >
          {row.image ? (
            <img src={row.image} alt="" width={16} height={16} />
          ) : null}
          <span>{tData(row.item_group)}</span>
        </button>
      ))}
    </div>
  );
};

export default ItemGroup;
