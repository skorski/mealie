/** Orders the recipe list by how likely the user is to like each recipe. */
export const BEST_MATCH_ORDER = "match";
export const FALLBACK_ORDER = "created_at";

/** Orders that need the user's own data, so other groups can't use them. */
const OWN_GROUP_ORDERS = ["last_made", BEST_MATCH_ORDER];

export function orderForGroup(orderBy: string, isOwnGroup: boolean): string {
  return !isOwnGroup && OWN_GROUP_ORDERS.includes(orderBy) ? FALLBACK_ORDER : orderBy;
}
