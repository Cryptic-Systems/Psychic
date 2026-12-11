#include "core/adaptive_headroom_budget.h"
#include <cmath>
#include <cstdio>
#include <limits>
using namespace dsp;
static int fail(int n) { std::fprintf(stderr,"adaptive_headroom_budget_tests failure %d\n",n); return n; }
int main() {
    HeadroomDemand d{};
    d.available_headroom_db=10.f;
    d.required_peak_reduction_db=3.f;
    d.safety_margin_db=1.f;
    d.requested_db={{4.f,4.f,4.f,4.f}};
    d.weight={{1.f,1.f,1.f,1.f}};
    auto a=UnifiedHeadroomAllocator::allocate(d);
    if (std::fabs(a.total_granted_db-6.f)>1e-4f) return fail(1);
    if (a.remaining_db>1e-4f || std::fabs(a.reserved_peak_reduction_db-3.f)>1e-5f) return fail(2);
    for (float v:a.granted_db) if (std::fabs(v-1.5f)>1e-4f) return fail(3);

    // A capped consumer's unused share is redistributed, not stranded.
    d.requested_db={{0.5f,4.f,4.f,4.f}};
    a=UnifiedHeadroomAllocator::allocate(d);
    if (std::fabs(a.total_granted_db-6.f)>1e-4f || a.granted_db[0]>0.5001f)
        return fail(4);
    if (a.granted_db[1]<=1.5f || a.granted_db[2]<=1.5f || a.granted_db[3]<=1.5f)
        return fail(5);

    // Insufficient headroom: safety reduction and margin consume the pool first.
    d.available_headroom_db=3.f;
    a=UnifiedHeadroomAllocator::allocate(d);
    if (a.total_granted_db>1e-5f) return fail(6);

    // Weights express priority without allowing the total grant to exceed pool.
    d.available_headroom_db=10.f;
    d.required_peak_reduction_db=0.f;
    d.safety_margin_db=1.f;
    d.requested_db={{6.f,6.f,6.f,6.f}};
    d.weight={{4.f,2.f,1.f,1.f}};
    a=UnifiedHeadroomAllocator::allocate(d);
    if (!(a.granted_db[0]>a.granted_db[1] && a.granted_db[1]>a.granted_db[2]-1e-5f))
        return fail(7);
    if (a.total_granted_db>9.0001f) return fail(8);

    // Invalid values fail closed rather than generating NaN/negative grants.
    d.available_headroom_db=std::numeric_limits<float>::quiet_NaN();
    d.required_peak_reduction_db=std::numeric_limits<float>::infinity();
    d.safety_margin_db=-2.f;
    d.requested_db[0]=std::numeric_limits<float>::quiet_NaN();
    a=UnifiedHeadroomAllocator::allocate(d);
    if (a.total_granted_db!=0.f || a.remaining_db!=0.f) return fail(9);
    for (float v:a.granted_db) if (!std::isfinite(v) || v<0.f) return fail(10);
    return 0;
}
