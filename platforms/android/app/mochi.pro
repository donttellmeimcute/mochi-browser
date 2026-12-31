# JNI methods are looked up by their exact names in mochi.c.
-keepclasseswithmembernames,includedescriptorclasses class io.github.donttellmeimcute.mochi.Engine {
    native <methods>;
}
