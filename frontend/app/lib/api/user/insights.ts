import { BaseAPI } from "../base/base-clients";
import { type QueryValue, route } from "~/lib/api/base/route";
import type {
  BlendDishOut,
  BlendOut,
  ChefNotesListItem,
  ChefNotesOut,
  CookOut,
  CookRequest,
  DiscoverAsksUpdate,
  DiscoverChoice,
  DiscoverRatingUpdate,
  DiscoverStateOut,
  ElevateOut,
  FindOut,
  FindQuery,
  InsightStatusOut,
  NetworkOut,
  PlanOut,
  PlanRequest,
  RecipeWeightsOut,
} from "~/lib/api/types/insights";

const prefix = "/api/insights";

const routes = {
  status: `${prefix}/status`,
  dishes: `${prefix}/dishes`,
  dishBlend: (dish: string) => `${prefix}/dishes/${encodeURIComponent(dish)}/blend`,
  dishNetwork: (dish: string) => `${prefix}/dishes/${encodeURIComponent(dish)}/network`,
  dishElevate: (dish: string) => `${prefix}/dishes/${encodeURIComponent(dish)}/elevate`,
  dishCook: (dish: string) => `${prefix}/dishes/${encodeURIComponent(dish)}/cook`,
  recipeBlend: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/blend`,
  recipeElevate: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/elevate`,
  recipeWeights: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/weights`,
  recipeChefNotes: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/chef-notes`,
  chefNotes: `${prefix}/chef-notes`,
  plan: `${prefix}/plan`,
  find: `${prefix}/find`,
  discover: `${prefix}/discover`,
  swipes: `${prefix}/discover/swipes`,
  undo: `${prefix}/discover/undo`,
  reset: `${prefix}/discover/reset`,
  asks: `${prefix}/discover/asks`,
  ratings: `${prefix}/discover/ratings`,
};

export interface BlendQuery {
  baseGrams?: number | null;
  exclude?: string[];
  require?: string[];
  avoid?: string[];
}

function blendParams(query: BlendQuery): Record<string, QueryValue> {
  const params: Record<string, QueryValue> = {};
  if (query.baseGrams) {
    params.baseGrams = query.baseGrams;
  }
  for (const key of ["exclude", "require", "avoid"] as const) {
    if (query[key]?.length) {
      params[key] = query[key];
    }
  }
  return params;
}

function findParams(query: FindQuery): Record<string, QueryValue> {
  const params: Record<string, QueryValue> = {};
  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value) ? value.length : value !== undefined && value !== null && value !== "" && value !== false) {
      params[key] = value;
    }
  }
  return params;
}

export class InsightsAPI extends BaseAPI {
  async getStatus() {
    return await this.requests.get<InsightStatusOut>(route(routes.status));
  }

  async getDishes() {
    return await this.requests.get<BlendDishOut[]>(route(routes.dishes));
  }

  async getDishBlend(dish: string, query: BlendQuery = {}) {
    return await this.requests.get<BlendOut>(route(routes.dishBlend(dish), blendParams(query)));
  }

  async getRecipeBlend(slug: string, query: BlendQuery = {}) {
    return await this.requests.get<BlendOut>(route(routes.recipeBlend(slug), blendParams(query)));
  }

  async getDishNetwork(dish: string) {
    return await this.requests.get<NetworkOut>(route(routes.dishNetwork(dish)));
  }

  async getDishElevate(dish: string, query: BlendQuery = {}) {
    const { baseGrams: _, ...rest } = query;
    return await this.requests.get<ElevateOut>(route(routes.dishElevate(dish), blendParams(rest)));
  }

  async getRecipeElevate(slug: string, avoid: string[] = []) {
    return await this.requests.get<ElevateOut>(route(routes.recipeElevate(slug), blendParams({ avoid })));
  }

  async getRecipeWeights(slug: string) {
    return await this.requests.get<RecipeWeightsOut>(route(routes.recipeWeights(slug)));
  }

  async getRecipeChefNotes(slug: string) {
    return await this.requests.get<ChefNotesOut>(route(routes.recipeChefNotes(slug)));
  }

  async getChefNotes() {
    return await this.requests.get<ChefNotesListItem[]>(route(routes.chefNotes));
  }

  async cook(dish: string, request: CookRequest) {
    return await this.requests.post<CookOut>(route(routes.dishCook(dish)), request);
  }

  async plan(request: PlanRequest) {
    return await this.requests.post<PlanOut>(route(routes.plan), request);
  }

  async find(query: FindQuery = {}) {
    return await this.requests.get<FindOut>(route(routes.find, findParams(query)));
  }

  async getDiscover() {
    return await this.requests.get<DiscoverStateOut>(route(routes.discover));
  }

  async swipe(recipeId: string, choice: DiscoverChoice) {
    return await this.requests.post<DiscoverStateOut>(route(routes.swipes), { recipeId, choice });
  }

  async undo() {
    return await this.requests.post<DiscoverStateOut>(route(routes.undo), {});
  }

  async reset() {
    return await this.requests.post<DiscoverStateOut>(route(routes.reset), {});
  }

  async setRating(rating: DiscoverRatingUpdate) {
    return await this.requests.put<DiscoverStateOut, DiscoverRatingUpdate>(route(routes.ratings), rating);
  }

  async setAsks(asks: DiscoverAsksUpdate) {
    return await this.requests.put<DiscoverStateOut, DiscoverAsksUpdate>(route(routes.asks), asks);
  }
}
