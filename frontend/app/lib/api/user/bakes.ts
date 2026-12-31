import { BaseAPI } from "../base/base-clients";
import { route } from "~/lib/api/base/route";
import type {
  BakeCrustRecipeOut,
  BakeLogCreate,
  BakeLogOut,
  BakeLogUpdate,
  BakePhotoOut,
  BakePhotoTag,
  BakeSaveAsCrustCreate,
  BakeSummaryOut,
} from "~/lib/api/types/baking";

const prefix = "/api/baking/bakes";

const routes = {
  bakes: prefix,
  summary: `${prefix}/summary`,
  bake: (id: string) => `${prefix}/${id}`,
  best: (id: string) => `${prefix}/${id}/best`,
  photos: (id: string) => `${prefix}/${id}/photos`,
  photo: (id: string, photoId: string) => `${prefix}/${id}/photos/${photoId}`,
  saveAsCrust: (id: string) => `${prefix}/${id}/save-as-crust`,
};

/** What a list of bakes or a summary is about. */
export interface BakeSubject {
  recipeId?: string | null;
  batchId?: string | null;
  pizzaBuildId?: string | null;
}

function subjectQuery(subject: BakeSubject) {
  const query: Record<string, string> = {};
  if (subject.recipeId) query.recipe_id = subject.recipeId;
  if (subject.batchId) query.batch_id = subject.batchId;
  if (subject.pizzaBuildId) query.pizza_build_id = subject.pizzaBuildId;
  return query;
}

export class BakesAPI extends BaseAPI {
  async list(subject: BakeSubject = {}) {
    return await this.requests.get<BakeLogOut[]>(route(routes.bakes, subjectQuery(subject)));
  }

  async get(id: string) {
    return await this.requests.get<BakeLogOut>(route(routes.bake(id)));
  }

  async create(data: BakeLogCreate) {
    return await this.requests.post<BakeLogOut>(route(routes.bakes), data);
  }

  async update(id: string, data: BakeLogUpdate) {
    return await this.requests.put<BakeLogOut, BakeLogUpdate>(route(routes.bake(id)), data);
  }

  async delete(id: string) {
    return await this.requests.delete<BakeLogOut>(route(routes.bake(id)));
  }

  async summary(subject: BakeSubject) {
    return await this.requests.get<BakeSummaryOut>(route(routes.summary, subjectQuery(subject)));
  }

  async star(id: string) {
    return await this.requests.post<BakeLogOut>(route(routes.best(id)), {});
  }

  async unstar(id: string) {
    return await this.requests.delete<BakeLogOut>(route(routes.best(id)));
  }

  async uploadPhoto(id: string, image: File, tag: BakePhotoTag) {
    const form = new FormData();
    form.append("image", image);
    form.append("tag", tag);
    return await this.requests.post<BakePhotoOut>(route(routes.photos(id)), form);
  }

  async deletePhoto(id: string, photoId: string) {
    return await this.requests.delete<BakePhotoOut>(route(routes.photo(id, photoId)));
  }

  async saveAsCrust(id: string, data: BakeSaveAsCrustCreate) {
    return await this.requests.post<BakeCrustRecipeOut>(route(routes.saveAsCrust(id)), data);
  }
}
