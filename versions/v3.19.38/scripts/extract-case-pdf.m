#import <AppKit/AppKit.h>
#include <errno.h>
#import <PDFKit/PDFKit.h>
#import <Vision/Vision.h>

static NSString *recognize(PDFPage *page, NSError **error) {
    NSRect bounds = [page boundsForBox:kPDFDisplayBoxMediaBox];
    CGFloat longestSide = MAX(bounds.size.width, bounds.size.height);
    if (longestSide <= 0) return nil;
    NSSize size = NSMakeSize(bounds.size.width * 2400 / longestSide, bounds.size.height * 2400 / longestSide);
    NSImage *thumbnail = [page thumbnailOfSize:size forBox:kPDFDisplayBoxMediaBox];
    NSRect rect = (NSRect){.size = size};
    CGImageRef image = [thumbnail CGImageForProposedRect:&rect context:nil hints:nil];
    if (!image) return nil;

    VNRecognizeTextRequest *request = [[VNRecognizeTextRequest alloc] init];
    request.recognitionLevel = VNRequestTextRecognitionLevelAccurate;
    NSArray<NSString *> *languages = [request supportedRecognitionLanguagesAndReturnError:error];
    if (![languages containsObject:@"zh-Hans"]) return nil;
    NSMutableArray<NSString *> *selected = [NSMutableArray array];
    for (NSString *language in @[@"zh-Hans", @"zh-Hant", @"en-US"]) {
        if ([languages containsObject:language]) [selected addObject:language];
    }
    request.recognitionLanguages = selected;
    VNImageRequestHandler *handler = [[VNImageRequestHandler alloc] initWithCGImage:image options:@{}];
    if (![handler performRequests:@[request] error:error]) return nil;
    NSMutableArray<NSString *> *lines = [NSMutableArray array];
    for (VNRecognizedTextObservation *observation in request.results) {
        VNRecognizedText *best = [observation topCandidates:1].firstObject;
        if (best.string.length) [lines addObject:best.string];
    }
    return [lines componentsJoinedByString:@"\n"];
}

static BOOL parsePageNumber(const char *input, char **end, NSUInteger *page) {
    if (*input < '0' || *input > '9') return NO;
    errno = 0;
    unsigned long long value = strtoull(input, end, 10);
    if (errno == ERANGE || value == 0 || value > NSUIntegerMax) return NO;
    *page = (NSUInteger)value;
    return YES;
}

static BOOL parsePageRange(const char *input, NSUInteger *first, NSUInteger *last) {
    char *end = NULL;
    if (!parsePageNumber(input, &end, first)) return NO;
    *last = *first;
    if (*end == '-') {
        if (!parsePageNumber(end + 1, &end, last)) return NO;
    }
    return *end == '\0' && *first <= *last;
}

static int usage(void) {
    fprintf(stderr, "用法：extract-case-pdf 卷宗.pdf [--ocr] [--pages N|N-M]\n");
    return 2;
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc < 2) return usage();
        BOOL forceOCR = NO;
        NSUInteger firstPage = 1;
        NSUInteger lastPage = 0;
        for (int arg = 2; arg < argc; arg++) {
            if (strcmp(argv[arg], "--ocr") == 0 && !forceOCR) {
                forceOCR = YES;
            } else if (strcmp(argv[arg], "--pages") == 0 && lastPage == 0 && arg + 1 < argc) {
                if (!parsePageRange(argv[++arg], &firstPage, &lastPage)) return usage();
            } else {
                return usage();
            }
        }
        NSURL *source = [NSURL fileURLWithPath:@(argv[1])];
        PDFDocument *document = [[PDFDocument alloc] initWithURL:source];
        if (!document || document.isLocked || !document.pageCount) {
            fprintf(stderr, "无法读取 PDF、文件已锁定或没有页面\n");
            return 1;
        }
        if (lastPage == 0) lastPage = document.pageCount;
        if (lastPage > document.pageCount) {
            fprintf(stderr, "请求的页码超出 PDF 总页数 %lu\n", (unsigned long)document.pageCount);
            return 2;
        }
        NSMutableArray *records = [NSMutableArray array];
        for (NSUInteger index = firstPage - 1; index < lastPage; index++) {
            @autoreleasepool {
                PDFPage *page = [document pageAtIndex:index];
                NSString *embedded = [(page.string ?: @"") stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
                NSString *meaningful = [[embedded componentsSeparatedByCharactersInSet:NSCharacterSet.alphanumericCharacterSet.invertedSet] componentsJoinedByString:@""];
                NSString *method = @"text-layer";
                NSString *text = embedded;
                NSString *message = nil;
                if (forceOCR || meaningful.length < 30) {
                    NSError *error = nil;
                    NSString *recognized = page ? recognize(page, &error) : nil;
                    method = recognized.length ? @"vision-ocr" : @"unavailable";
                    if (recognized.length) {
                        text = recognized;
                    } else {
                        message = error.localizedDescription ?: @"页面无法识别或未返回文字";
                    }
                }
                [records addObject:@{
                    @"pdfPage": @(index + 1),
                    @"pdfPageLabel": page.label ?: NSNull.null,
                    @"method": method,
                    @"text": text,
                    @"reviewRequired": ([method isEqualToString:@"text-layer"] ? @NO : @YES),
                    @"error": message ?: NSNull.null
                }];
            }
        }
        NSError *error = nil;
        NSData *json = [NSJSONSerialization dataWithJSONObject:@{
            @"source": source.lastPathComponent,
            @"pageCount": @(document.pageCount),
            @"pages": records
        } options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:&error];
        if (!json) {
            fprintf(stderr, "%s\n", error.localizedDescription.UTF8String);
            return 1;
        }
        if (fwrite(json.bytes, 1, json.length, stdout) != json.length || fputc('\n', stdout) == EOF) return 1;
        return fflush(stdout) == 0 ? 0 : 1;
    }
}
