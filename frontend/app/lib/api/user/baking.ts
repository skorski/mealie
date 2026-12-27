import { BaseAPI } from "../base/base-clients";
import { route } from "~/lib/api/base/route";
import type {
  BakingImportOut,
  BakingImportRequest,
  BakingOverridesUpdate,
  BakingRecipeDetailOut,
  BakingRecipePagination,
  BakingRescanOut,
  BakingScaleItem,
  BakingScaleMode,
  BakingSimilarOut,
  BakingSourceOut,
  DoughItemTypeCreate,
  DoughItemTypeOut,
  FlourClass,
} from "~/lib/api/types/baking";
import type { RecipeOut } from "~/lib/api/types/recipe";

const prefix = "/api/baking";

const routes = {
  recipes: `${prefix}/recipes`,
  recipe: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}`,
  similar: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/similar`,
  overrides: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/overrides`,
  scale: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/scale`,
  review: `${prefix}/review`,
  rescan: `${prefix}/rescan`,
  sources: `${prefix}/sources`,
  sourceImport: (key: string) => `${prefix}/sources/${encodeURIComponent(key)}/import`,
  itemTypes: `${prefix}/item-types`,
  itemType: (id: string) => `${prefix}/item-types/${id}`,
};

export type BakingKindQuery = "bread" | "pizza" | "dough" | "any";
export type BakingStatusQuery = "ready" | "needs_review" | "listed" | "not_dough" | "failed" | "any";

export interface BakingListQuery {
  kind?: BakingKindQuery;
  status?: BakingStatusQuery;
  queryFilter?: string;
  page?: number;
  perPage?: number;
}

export interface BakingScaleBody {
  items: BakingScaleItem[];
  wastePct?: number;
  percentEdits?: Record<string, number>;
  flourMix?: Partial<Record<FlourClass, number>> | null;
  mode: BakingScaleMode;
}

export class BakingAPI extends BaseAPI {
  async getRecipes(query: BakingListQuery = {}) {
    const params: Record<string, string | number> = { kind: query.kind ?? "bread", status: query.status ?? "ready" };
    if (query.queryFilter) {
      params.queryFilter = query.queryFilter;
    }
    params.page = query.page ?? 1;
    params.perPage = query.perPage ?? -1;
    return await this.requests.get<BakingRecipePagination>(route(routes.recipes, params));
  }

  async getRecipe(slug: string) {
    return await this.requests.get<BakingRecipeDetailOut>(route(routes.recipe(slug)));
  }

  async getSimilar(slug: string) {
    return await this.requests.get<BakingSimilarOut[]>(route(routes.similar(slug)));
  }

  async updateOverrides(slug: string, data: BakingOverridesUpdate) {
    return await this.requests.put<BakingRecipeDetailOut, BakingOverridesUpdate>(route(routes.overrides(slug)), data);
  }

  async scale(slug: string, data: BakingScaleBody) {
    return await this.requests.post<RecipeOut>(route(routes.scale(slug)), data);
  }

  async getReview() {
    return await this.requests.get<BakingRecipeDetailOut[]>(route(routes.review));
  }

  async rescan() {
    return await this.requests.post<BakingRescanOut>(route(routes.rescan), {});
  }

  async getSources() {
    return await this.requests.get<BakingSourceOut[]>(route(routes.sources));
  }

  async importFromSource(key: string, data: BakingImportRequest) {
    return await this.requests.post<BakingImportOut>(route(routes.sourceImport(key)), data);
  }

  async getItemTypes() {
    return await this.requests.get<DoughItemTypeOut[]>(route(routes.itemTypes));
  }

  async createItemType(data: DoughItemTypeCreate) {
    return await this.requests.post<DoughItemTypeOut>(route(routes.itemTypes), data);
  }

  async deleteItemType(id: string) {
    return await this.requests.delete<DoughItemTypeOut>(route(routes.itemType(id)));
  }
}
