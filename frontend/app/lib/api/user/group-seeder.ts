import { BaseAPI } from "../base/base-clients";
import type { SuccessResponse } from "~/lib/api/types/response";
import type { SeederConfig } from "~/lib/api/types/group";
import type { SeederOut } from "~/lib/api/types/baking";
import type { PizzaSeedRequest } from "~/lib/api/types/pizza";

const prefix = "/api";

const routes = {
  base: `${prefix}/groups/seeders`,
  foods: `${prefix}/groups/seeders/foods`,
  units: `${prefix}/groups/seeders/units`,
  baking: `${prefix}/groups/seeders/baking`,
  pizza: `${prefix}/groups/seeders/pizza`,
};

export class GroupDataSeederApi extends BaseAPI {
  foods(payload: SeederConfig) {
    return this.requests.post<SuccessResponse>(routes.foods, payload);
  }

  units(payload: SeederConfig) {
    return this.requests.post<SuccessResponse>(routes.units, payload);
  }

  baking() {
    return this.requests.post<SeederOut>(routes.baking, {});
  }

  pizza(payload: PizzaSeedRequest = { includeReferences: true }) {
    return this.requests.post<SeederOut>(routes.pizza, payload);
  }
}
