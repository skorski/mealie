import { BaseAPI } from "../base/base-clients";
import { type QueryValue, route } from "~/lib/api/base/route";
import type {
  BlendDishOut,
  BlendOut,
  DiscoverChoice,
  DiscoverStateOut,
  InsightStatusOut,
} from "~/lib/api/types/insights";

const prefix = "/api/insights";

const routes = {
  status: `${prefix}/status`,
  dishes: `${prefix}/dishes`,
  dishBlend: (dish: string) => `${prefix}/dishes/${encodeURIComponent(dish)}/blend`,
  recipeBlend: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}/blend`,
  discover: `${prefix}/discover`,
  swipes: `${prefix}/discover/swipes`,
  undo: `${prefix}/discover/undo`,
  reset: `${prefix}/discover/reset`,
};

export interface BlendQuery {
  baseGrams?: number | null;
  exclude?: string[];
}

function blendParams(query: BlendQuery): Record<string, QueryValue> {
  const params: Record<string, QueryValue> = {};
  if (query.baseGrams) {
    params.baseGrams = query.baseGrams;
  }
  if (query.exclude?.length) {
    params.exclude = query.exclude;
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
}
