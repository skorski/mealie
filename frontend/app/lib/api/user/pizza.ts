import { BaseAPI } from "../base/base-clients";
import { route } from "~/lib/api/base/route";
import type { FoodAffinitiesOut, FoodAffinityIn } from "~/lib/api/types/baking";
import type {
  CrustCatalogOut,
  PizzaBuildIn,
  PizzaBuildOut,
  PizzaComponentOut,
  PizzaExploreOut,
  PizzaLibraryOut,
  PizzaPlanOut,
  PizzaPlanRequest,
  PizzaRecipeOut,
  PizzaRecipeUpdate,
  PizzaRecommendOut,
  PizzaRecommendRequest,
  PizzaScoreOut,
  PizzaScoreRequest,
  PizzaSlot,
  PizzaStyleOut,
} from "~/lib/api/types/pizza";
import type { RecipeOut } from "~/lib/api/types/recipe";

const prefix = "/api/pizza";

const routes = {
  styles: `${prefix}/styles`,
  crusts: `${prefix}/crusts`,
  components: `${prefix}/components`,
  recipes: `${prefix}/recipes`,
  recipe: (slug: string) => `${prefix}/recipes/${encodeURIComponent(slug)}`,
  library: `${prefix}/library`,
  recommend: `${prefix}/recommend`,
  score: `${prefix}/score`,
  plan: `${prefix}/plan`,
  explore: (foodId: string) => `${prefix}/explore/${foodId}`,
  builds: `${prefix}/builds`,
  build: (id: string) => `${prefix}/builds/${id}`,
  buildRecipe: (id: string) => `${prefix}/builds/${id}/recipe`,
  affinity: (foodId: string, otherId: string) => `/api/foods/${foodId}/affinities/${otherId}`,
};

export type PizzaRecipeStatus = "ready" | "no_parts" | "too_many_parts" | "any";

export class PizzaAPI extends BaseAPI {
  async getStyles() {
    return await this.requests.get<PizzaStyleOut[]>(route(routes.styles));
  }

  async getCrusts() {
    return await this.requests.get<CrustCatalogOut>(route(routes.crusts));
  }

  async getComponents(slot?: PizzaSlot) {
    return await this.requests.get<PizzaComponentOut[]>(route(routes.components, slot ? { slot } : {}));
  }

  async getRecipes(status: PizzaRecipeStatus = "ready") {
    return await this.requests.get<PizzaRecipeOut[]>(route(routes.recipes, { status }));
  }

  async updateRecipe(slug: string, data: PizzaRecipeUpdate) {
    return await this.requests.put<PizzaRecipeOut, PizzaRecipeUpdate>(route(routes.recipe(slug)), data);
  }

  async getLibrary() {
    return await this.requests.get<PizzaLibraryOut>(route(routes.library));
  }

  async recommend(data: PizzaRecommendRequest) {
    return await this.requests.post<PizzaRecommendOut>(route(routes.recommend), data);
  }

  async score(data: PizzaScoreRequest) {
    return await this.requests.post<PizzaScoreOut>(route(routes.score), data);
  }

  async plan(data: PizzaPlanRequest) {
    return await this.requests.post<PizzaPlanOut>(route(routes.plan), data);
  }

  async explore(foodId: string) {
    return await this.requests.get<PizzaExploreOut>(route(routes.explore(foodId)));
  }

  async setAffinity(foodId: string, otherId: string, data: FoodAffinityIn) {
    return await this.requests.put<FoodAffinitiesOut, FoodAffinityIn>(route(routes.affinity(foodId, otherId)), data);
  }

  async deleteAffinity(foodId: string, otherId: string) {
    return await this.requests.delete<FoodAffinitiesOut>(route(routes.affinity(foodId, otherId)));
  }

  async getBuilds() {
    return await this.requests.get<PizzaBuildOut[]>(route(routes.builds));
  }

  async getBuild(id: string) {
    return await this.requests.get<PizzaBuildOut>(route(routes.build(id)));
  }

  async createBuild(data: PizzaBuildIn) {
    return await this.requests.post<PizzaBuildOut>(route(routes.builds), data);
  }

  async updateBuild(id: string, data: PizzaBuildIn) {
    return await this.requests.put<PizzaBuildOut, PizzaBuildIn>(route(routes.build(id)), data);
  }

  async deleteBuild(id: string) {
    return await this.requests.delete<PizzaBuildOut>(route(routes.build(id)));
  }

  async saveBuildAsRecipe(id: string) {
    return await this.requests.post<RecipeOut>(route(routes.buildRecipe(id)), {});
  }
}
