// MMD Atelier. Isolated Bullet 2.75 preview worker. PMX units, single precision.
// Input and output use little-endian float32. No working files or network I/O.
#include <btBulletDynamicsCommon.h>
#include <BulletDynamics/ConstraintSolver/btGeneric6DofSpringConstraint.h>
#include <stdio.h>
#include <io.h>
#include <fcntl.h>
#include <stdlib.h>
#include <cmath>
#include <vector>

static void readn(void* p, int n) {
    if (fread(p, 4, n, stdin) != (size_t)n) exit(2);
}
static void floats(float* p, int n) {
    readn(p, n);
    for (int i = 0; i < n; ++i)
        if (!std::isfinite(p[i]) || std::fabs(p[i]) > 100000) exit(3);
}
static btVector3 vec(const float* p) { return btVector3(p[0], p[1], p[2]); }
static btTransform restPose(float* p) {
    btQuaternion q;
    q.setEuler(p[4], p[3], p[5]);  // PMX rigid body: Y-X-Z
    return btTransform(q, vec(p));
}
// A normalized short-arc blend is exact for the half-step at 60 Hz. Avoid the
// old Bullet slerp singularity when a VMD switches quaternion hemispheres.
static btTransform between(const btTransform& a, const btTransform& b, float f) {
    if (f >= 1) return b;
    const auto p = a.getRotation(), q = b.getRotation();
    auto t = p * (1 - f) + q * (p.dot(q) < 0 ? -f : f);
    if (!(t.length2() > 1e-10f)) t = q;
    return btTransform(t.normalized(), a.getOrigin().lerp(b.getOrigin(), f));
}
struct GroundFilter final : btOverlapFilterCallback {
    const btRigidBody* ground;
    bool needBroadphaseCollision(btBroadphaseProxy* a, btBroadphaseProxy* b) const override {
        if (a->m_clientObject == ground || b->m_clientObject == ground) return true;
        return (a->m_collisionFilterGroup & b->m_collisionFilterMask) &&
               (b->m_collisionFilterGroup & a->m_collisionFilterMask);
    }
};

int main() {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    int header[7]; readn(header, 7);
    int n = header[1], nj = header[2], nf = header[3], steps = header[4], warmup = header[5];
    float gravity; floats(&gravity, 1);
    if (header[0] != 0x41323735 || n < 1 || n > 512 || nj < 0 || nj > 1024 ||
        nf < 1 || nf > 3601 || n * nf > 500000 || (steps != 1 && steps != 2 && steps != 4) ||
        warmup < 0 || warmup > 60 || gravity < 0 || gravity > 30) return 3;
    // Bit 0 enables the floor. Bit 1 splits the fast profile's long step
    // for tiny bodies, keeping a smaller iteration budget than 60 Hz.
    const bool splitFast = (header[6] & 2) != 0;
    if (splitFast && steps != 1) return 3;
    if (splitFast) steps = 2;
    btDefaultCollisionConfiguration cfg;
    btCollisionDispatcher dispatcher(&cfg);
    btDbvtBroadphase broad;
    btSequentialImpulseConstraintSolver solver;
    btDiscreteDynamicsWorld world(&dispatcher, &broad, &solver, &cfg);
    const int iterations = header[4] == 1 ? 16 : 18;
    world.getSolverInfo().m_numIterations = iterations;
    world.setGravity(btVector3(0, -10 * gravity, 0));
    btStaticPlaneShape plane(btVector3(0, 1, 0), 0);
    btRigidBody ground(0, nullptr, &plane);
    GroundFilter filter;
    if (header[6] & 1) {
        filter.ground = &ground;
        broad.getOverlappingPairCache()->setOverlapFilterCallback(&filter);
        world.addRigidBody(&ground);
    }
    std::vector<btRigidBody*> bodies(n);
    std::vector<btTransform> rest(n), offset(n), inverse(n), prev(n), next(n), drive(n), solved(n);
    std::vector<int> mode(n), parent(n), order;
    std::vector<btTypedConstraint*> constraints;
    for (int i = 0; i < n; ++i) {
        // group, mask, shape, size, position, rotation, physical constants,
        // mode, bind bone position, nearest simulated parent.
        float b[22]; floats(b, 22);
        mode[i] = int(b[17]); parent[i] = int(b[21]);
        if (parent[i] < -1 || parent[i] >= n || b[0] < 0 || b[0] > 15 ||
            b[1] < 0 || b[1] > 65535 || b[2] < 0 || b[2] > 2 ||
            b[3] <= 0 || b[4] <= 0 || b[5] <= 0 || b[12] < 0 ||
            mode[i] < 0 || mode[i] > 2) return 4;
        rest[i] = restPose(b + 6);
        offset[i] = rest[i];
        offset[i].getOrigin() -= vec(b + 18);
        inverse[i] = offset[i].inverse();
        btCollisionShape* shape;
        if (b[2] == 0) shape = new btSphereShape(b[3]);
        else if (b[2] == 1) shape = new btBoxShape(vec(b + 3));
        else shape = new btCapsuleShape(b[3], b[4]);
        btVector3 inertia(0, 0, 0);
        float mass = mode[i] ? b[12] : 0;
        if (mass > 0) shape->calculateLocalInertia(mass, inertia);
        auto ms = new btDefaultMotionState(rest[i]);
        btRigidBody::btRigidBodyConstructionInfo info(mass, ms, shape, inertia);
        info.m_linearDamping = b[13]; info.m_angularDamping = b[14];
        info.m_restitution = b[15]; info.m_friction = b[16];
        info.m_additionalDamping = true;
        auto rb = bodies[i] = new btRigidBody(info);
        if (!mode[i]) rb->setCollisionFlags(rb->getCollisionFlags() | btCollisionObject::CF_KINEMATIC_OBJECT);
        rb->setActivationState(DISABLE_DEACTIVATION);
        // PMX stores an allow mask, not a list of excluded groups.
        world.addRigidBody(rb, (short)(1 << int(b[0])), (short)int(b[1]));
    }
    std::vector<bool> done(n);
    while ((int)order.size() < n) {
        const auto old = order.size();
        for (int i = 0; i < n; ++i)
            if (!done[i] && (parent[i] < 0 || done[parent[i]])) {
                order.push_back(i); done[i] = true;
            }
        if (old == order.size()) return 4;
    }
    for (int i = 0; i < nj; ++i) {
        float j[26]; floats(j, 26);
        int a = int(j[0]), b = int(j[1]);
        if (a < 0 || a >= n || b < 0 || b >= n || a == b) return 4;
        btMatrix3x3 basis;
        basis.setEulerZYX(j[5],j[6],j[7]);
        btTransform frame(basis, vec(j + 2));
        auto c = new btGeneric6DofSpringConstraint(*bodies[a], *bodies[b],
            rest[a].inverse() * frame, rest[b].inverse() * frame, true);
        c->setLinearLowerLimit(vec(j + 8)); c->setLinearUpperLimit(vec(j + 11));
        c->setAngularLowerLimit(vec(j + 14)); c->setAngularUpperLimit(vec(j + 17));
        // In 2.75 a limit exactly at its rest value creates no constraint
        // row. A locked axis then falls under gravity for one substep and
        // snaps back on the next. Keep a zero-speed row active at equality.
        auto linear = c->getTranslationalLimitMotor();
        linear->m_restitution = 0.2f;  // linear ERP in Bullet 2.75
        for (int k = 0; k < 3; ++k) {
            auto angular = c->getRotationalLimitMotor(k);
            angular->m_ERP = 0.2f;
            if (j[8+k] == j[11+k]) {
                linear->m_enableMotor[k] = true;
                linear->m_targetVelocity[k] = 0;
                linear->m_maxMotorForce[k] = SIMD_INFINITY;
            }
            if (j[14+k] == j[17+k]) {
                angular->m_enableMotor = true;
                angular->m_targetVelocity = 0;
                angular->m_maxMotorForce = SIMD_INFINITY;
            }
        }
        for (int k = 0; k < 6; ++k) if (j[20+k] > 0) {
            c->enableSpring(k, true);
            c->setStiffness(k, j[20+k]);
            // The 2.75 spring motor uses fps * damping * k / iterations.
            // Limit its requested displacement to 1/8 of the error per step
            // without changing the PMX stiffness or available spring impulse.
            c->setDamping(k, btMin(1.f, (0.125f * iterations) / j[20+k]));
        }
        c->setEquilibriumPoint();
        world.addConstraint(c, true);
        constraints.push_back(c);
    }
    for (int f = 0; f < nf; ++f) {
        for (int i = 0; i < n; ++i) {
            float p[7]; floats(p, 7);
            btQuaternion q(p[3],p[4],p[5],p[6]);
            if (!(q.length2() > 1e-10f)) q = btQuaternion(0,0,0,1);
            next[i] = btTransform(q.normalized(),vec(p));
            if (!f) {
                prev[i] = next[i];
                auto initial = next[i] * offset[i];
                bodies[i]->setCenterOfMassTransform(initial);
                bodies[i]->setInterpolationWorldTransform(initial);
                bodies[i]->getMotionState()->setWorldTransform(initial);
            }
        }
        // Drive collision proxies at subframe positions, including rotations.
        // Replaying a frame-zero pose for warmup never consumes animation time.
        const int count = f ? steps : warmup * steps;
        for (int sub = 1; sub <= (count ? count : 1); ++sub) {
            for (int i = 0; i < n; ++i) {
                drive[i] = between(prev[i], next[i], f ? float(sub) / steps : 1.f);
                if (!mode[i]) bodies[i]->getMotionState()->setWorldTransform(drive[i] * offset[i]);
            }
            if (count) world.stepSimulation(1.f / (30 * steps), 0);
            for (int i : order) {
                auto rb = bodies[i];
                solved[i] = rb->getWorldTransform() * inverse[i];
                if (mode[i] == 2) {
                    // Aligned bodies pass on rotation but retain the animated
                    // bone origin, including motion of a simulated ancestor.
                    const int p = parent[i];
                    btVector3 anchor = drive[i].getOrigin();
                    if (p >= 0) anchor = solved[p] * (drive[p].inverse() * anchor);
                    solved[i].setOrigin(anchor);
                    auto aligned = solved[i] * offset[i];
                    rb->setCenterOfMassTransform(aligned);
                    rb->getMotionState()->setWorldTransform(aligned);
                }
            }
        }
        for (int i = 0; i < n; ++i) {
            auto v = solved[i].getOrigin(); auto q = solved[i].getRotation();
            float out[] = {v.x(),v.y(),v.z(),q.x(),q.y(),q.z(),q.w()};
            if (fwrite(out,4,7,stdout) != 7) return 5;
        }
        prev.swap(next);
    }
    for (auto c : constraints) { world.removeConstraint(c); delete c; }
    for (auto b : bodies) {
        world.removeRigidBody(b);
        delete b->getMotionState();
        delete b->getCollisionShape();
        delete b;
    }
    if (header[6] & 1) {
        world.removeRigidBody(&ground);
        broad.getOverlappingPairCache()->setOverlapFilterCallback(nullptr);
    }
    return fflush(stdout) == 0 ? 0 : 5;
}
