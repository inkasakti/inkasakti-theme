export const expandItemGroups = (rows, roots) => {
	const children = new Map();
	for (const { item_group, parent_item_group } of rows) {
		if (!parent_item_group) continue;
		const siblings = children.get(parent_item_group) ?? [];
		siblings.push(item_group);
		children.set(parent_item_group, siblings);
	}

	const expanded = new Set(roots);
	for (const group of expanded) {
		for (const child of children.get(group) ?? []) expanded.add(child);
	}
	return expanded;
};
