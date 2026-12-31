#include <jni.h>
#include <stdint.h>
#include "mochi_core.h"

#define METHOD(name) Java_io_github_donttellmeimcute_mochi_Engine_##name

static void fail(JNIEnv *env) {
    jclass type = (*env)->FindClass(env, "java/lang/IllegalStateException");
    if (type) (*env)->ThrowNew(env, type, "Mochi core error");
}

// One worker owns the Blood handle. Java sends UTF-8 byte strings, avoiding
// JNI's modified UTF-8 representation of embedded NULs and surrogate pairs.
JNIEXPORT jlong JNICALL METHOD(invoke)(JNIEnv *env, jclass type, jint op,
                                      jlong handle, jbyteArray input, jlong arg, jint kind) {
    (void)type;
    if (op == 0) {
        if (!mochi_close(handle) || blood_last_trap_code()) fail(env);
        return 0;
    }
    if (!input) { fail(env); return 0; }
    jsize size = (*env)->GetArrayLength(env, input);
    jbyte *raw = (*env)->GetByteArrayElements(env, input, NULL);
    if (!raw) return 0; // exception pending
    const uint8_t *p = (const uint8_t *)raw;
    uint64_t result = 0;
    switch (op) {
        case 1: result = mochi_open(p, size); break;
        case 2: result = mochi_load(handle, p, size, kind); break;
        case 3: result = mochi_entities(handle, p, size); break;
        case 4: result = mochi_config(handle, p, size); break;
        case 5: result = mochi_dispatch(handle, p, size); break;
        case 6: result = mochi_web_url(p, size); break;
        case 7: result = mochi_request(handle, arg, p, size, kind); break;
        case 8: result = mochi_reader(handle, p, size); break;
        default: break;
    }
    (*env)->ReleaseByteArrayElements(env, input, raw, JNI_ABORT);
    if (op < 1 || op > 8 || blood_last_trap_code()) fail(env);
    return (jlong)result;
}

JNIEXPORT jbyteArray JNICALL METHOD(readReply)(JNIEnv *env, jclass type, jlong handle, jlong n) {
    (void)type;
    if (n <= 0 || n > 16777216) { fail(env); return NULL; }
    jbyteArray out = (*env)->NewByteArray(env, (jsize)n);
    if (!out) return NULL;
    jbyte *bytes = (*env)->GetByteArrayElements(env, out, NULL);
    if (!bytes) return NULL;
    uint64_t copied = mochi_read(handle, (uint8_t *)bytes, (size_t)n);
    (*env)->ReleaseByteArrayElements(env, out, bytes, 0);
    if (copied != (uint64_t)n || blood_last_trap_code()) { fail(env); return NULL; }
    return out;
}
