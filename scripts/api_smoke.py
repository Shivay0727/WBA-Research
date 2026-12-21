"""Local-only HTTP acceptance test with status and latency summary."""
import json
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request, HTTPRedirectHandler


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect")


def main():
    http = build_opener(ProxyHandler({}), LocalOnly())
    times = []
    statuses = []
    def call(route, body=None, expected=200):
        request = Request("http://127.0.0.1:8080/"+route,
                          data=None if body is None else json.dumps(body).encode(),
                          headers={"Content-Type":"application/json"})
        start = perf_counter()
        try:
            reply = http.open(request, timeout=5)
        except HTTPError as e:
            reply = e
        with reply:
            result = json.load(reply)
            if reply.status != expected:
                raise ValueError((route, reply.status))
            statuses.append(reply.status)
        times.append((perf_counter()-start)*1000)
        return result

    path = "v1/simulation/"
    sample = dict(target_id="fixture",in_path=True,gap_m=6,range_rate_mps=-2)
    if call("health").get("status") != "ok" or not call(path+"fcw",sample)["warning"]:
        raise ValueError("Health or TTC boundary failed")
    call(path+"fcw",{},422)
    sample.update(ego_speed_mps=12,lead_acceleration_mps2=-2)
    probability = call(path+"risk", sample)["contact_probability"]
    if not 0 <= probability <= 1:
        raise ValueError("Invalid probability")
    sample.update(available_mu=.55,policy="adaptive")
    demand = call(path+"demand",sample)["simulated_deceleration_mps2"]
    if not 0 <= demand <= .55*9.81:
        raise ValueError("Friction limit exceeded")
    if call(path+"friction",dict(deceleration_mps2=2,traction_limited=False))["estimate"] is not None:
        raise ValueError("Unexpected friction estimate")
    print(json.dumps(dict(statuses=statuses, elapsed_ms=times)))


if __name__ == "__main__":
    main()
