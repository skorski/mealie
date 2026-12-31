import { BaseAPI } from "../base/base-clients";
import { route } from "~/lib/api/base/route";
import type { DoughBatchCreate, DoughBatchOut } from "~/lib/api/types/baking";

const prefix = "/api/baking/batches";

const routes = {
  batches: prefix,
  batch: (id: string) => `${prefix}/${id}`,
};

export class DoughBatchesAPI extends BaseAPI {
  /** Newest first, for one recipe or all of them. */
  async list(recipeId?: string | null) {
    return await this.requests.get<DoughBatchOut[]>(route(routes.batches, recipeId ? { recipe_id: recipeId } : {}));
  }

  async get(id: string) {
    return await this.requests.get<DoughBatchOut>(route(routes.batch(id)));
  }

  async create(data: DoughBatchCreate) {
    return await this.requests.post<DoughBatchOut>(route(routes.batches), data);
  }

  async remove(id: string) {
    return await this.requests.delete<DoughBatchOut>(route(routes.batch(id)));
  }
}
